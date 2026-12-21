import { useMemo, useState } from "react";
import {
  Box, Grid, Select, SimpleGrid, Stack, Tab, TabList, TabPanel, TabPanels, Table, Tabs, Tbody, Td, Text, Th, Thead, Tr,
} from "@chakra-ui/react";
import { useApi } from "../api.js";
import { EnTete, Etat, Kpi, Limites, Panneau } from "../composants/base.jsx";
import Graphique, { C, CarteFrance, PALETTE, libellesMarques, marquer } from "../composants/Graphique.jsx";
import Tableau from "../composants/Tableau.jsx";
import { useFiltres, usePortee } from "../filtres.jsx";
import { nombre, pct } from "../format.js";

const court = (s, n = 38) => (s && s.length > n ? s.slice(0, n - 1) + "…" : s);

// Une famille est « sélectionnée » si le filtre FAP la désigne, elle ou son domaine.
const dansFap = (fap, code) => !!fap && !!code && code.startsWith(fap);

function barres(lignes, champ, nom, couleur, fap, fmt = nombre) {
  const sel = (i) => dansFap(fap, lignes[i].code_fap);
  return {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: fmt },
    grid: { left: 8, right: 44 },
    xAxis: { type: "value", axisLabel: { formatter: (v) => fmt(v) } },
    yAxis: { type: "category", inverse: true, data: lignes.map((x) => court(x.libelle)), axisLabel: libellesMarques(sel) },
    series: [{ name: nom, type: "bar", data: marquer(lignes.map((x) => x[champ]), sel), barWidth: 12,
      itemStyle: { color: couleur },
      label: { show: true, position: "right", formatter: (p) => fmt(p.value), fontSize: 11 } }],
  };
}

function Comparaison({ refs }) {
  // Valeurs « r11 » (région 11) ou « d75 » (département 75).
  const [a, setA] = useState("r11");
  const [b, setB] = useState("r84");
  const options = [
    ...refs.regions.map((r) => ({ v: `r${r.code_region}`, l: `Région · ${r.libelle}` })),
    ...refs.departements.map((d) => ({ v: `d${d.code_departement}`, l: `${d.code_departement} · ${d.libelle}` })),
  ];
  const p = (x) => (x[0] === "d" ? { code_departement: x.slice(1) } : { code_region: x.slice(1) });
  const ra = useApi("/marche", p(a));
  const rb = useApi("/marche", p(b));
  const lignes = [
    ["Projets de recrutement", (m) => nombre(m.totaux.projets)],
    ["Projets difficiles", (m) => nombre(m.totaux.difficiles)],
    ["Part difficile", (m) => pct(m.totaux.part_difficile)],
    ["Projets saisonniers", (m) => nombre(m.totaux.saisonniers)],
    ["Part saisonnière", (m) => pct(m.totaux.part_saisonnier)],
    ["Familles demandées", (m) => nombre(m.totaux.familles)],
    ["Bassins d'emploi", (m) => nombre(m.totaux.bassins)],
    ["1re famille demandée", (m) => m.familles[0]?.libelle ?? "n.d."],
    ["1re famille en tension", (m) => m.tension[0]?.libelle ?? "n.d."],
  ];
  const sel = (val, set) => (
    <Select size="sm" value={val} onChange={(e) => set(e.target.value)} aria-label="Territoire à comparer">
      {options.map((o) => <option key={o.v} value={o.v}>{o.l}</option>)}
    </Select>
  );
  return (
    <Panneau titre="Comparer deux territoires" sousTitre="Deux régions, deux départements, ou une région et un département (toutes familles)">
      <SimpleGrid columns={{ base: 1, md: 2 }} spacing={3} mb={4}>{sel(a, setA)}{sel(b, setB)}</SimpleGrid>
      <Etat charge={(ra.charge || rb.charge) && !(ra.donnees && rb.donnees)} erreur={ra.erreur || rb.erreur}>
        {ra.donnees && rb.donnees && (
          <Box overflowX="auto">
            <Table size="sm">
              <Thead><Tr><Th>Indicateur</Th><Th>{ra.donnees.territoire}</Th><Th>{rb.donnees.territoire}</Th></Tr></Thead>
              <Tbody>{lignes.map(([l, f]) => (
                <Tr key={l}><Td color="discret">{l}</Td><Td fontWeight="600">{f(ra.donnees)}</Td><Td fontWeight="600">{f(rb.donnees)}</Td></Tr>
              ))}</Tbody>
            </Table>
          </Box>
        )}
      </Etat>
    </Panneau>
  );
}

export default function Marche() {
  const F = useFiltres();
  const fapMetier = F.metier ? F.index?.metiers.get(F.metier)?.code_fap : null;
  usePortee({ region: true, dep: true, fap: true,
    metier: fapMetier || !F.metier ? true : "ce métier n'est relié à aucune famille FAP (seuls les 8 pilotes le sont)" });
  const m = useApi("/marche", { code_region: F.region, code_departement: F.dep, code_fap: F.fap });
  const d = m.donnees;
  const libFap = d?.fap ? `${d.fap.libelle} (${d.fap.code_fap})` : null;

  const optRegions = useMemo(() => {
    if (!d) return null;
    const sel = (i) => d.regions[i].code_region === F.region;
    return {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0 }, grid: { top: 32 },
      xAxis: { type: "value" },
      yAxis: { type: "category", inverse: true, data: d.regions.map((r) => court(r.libelle, 28)), axisLabel: libellesMarques(sel) },
      series: [
        { name: "Projets non difficiles", type: "bar", stack: "t", data: marquer(d.regions.map((r) => r.projets - r.difficiles), sel, { couleur: "#9ED6D6" }), color: C.clair, barWidth: 12 },
        { name: "Projets difficiles", type: "bar", stack: "t", data: marquer(d.regions.map((r) => r.difficiles), sel), color: C.brand, barWidth: 12 },
      ],
    };
  }, [d, F.region]);

  const top = useMemo(() => (d ? d.familles.slice(0, 15) : []), [d]);
  const optVolume = useMemo(() => {
    if (!d) return null;
    const sel = (i) => dansFap(F.fap, top[i].code_fap);
    return {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0 }, grid: { top: 32 },
      xAxis: { type: "value" },
      yAxis: { type: "category", inverse: true, data: top.map((f) => court(f.libelle)), axisLabel: libellesMarques(sel) },
      series: [
        { name: "Projets", type: "bar", data: top.map((f) => f.projets), barGap: "-100%", barWidth: 12, color: C.clair },
        { name: "dont difficiles", type: "bar", data: marquer(top.map((f) => f.difficiles), sel), barWidth: 12, color: C.brand },
      ],
    };
  }, [d, top, F.fap]);

  const optFamilles = useMemo(() => d && {
    tooltip: { trigger: "item", formatter: (p) => `${p.name}<br/>${nombre(p.value)} projets<br/><span style="opacity:.7">Cliquer pour filtrer</span>` },
    series: [{
      type: "treemap", roam: false, nodeClick: false, breadcrumb: { show: false }, top: 0, left: 0, right: 0, bottom: 0,
      label: { fontSize: 12, overflow: "truncate", color: "#fff" }, upperLabel: { show: false },
      itemStyle: { borderColor: "transparent", borderWidth: 2, gapWidth: 2 },
      data: d.grandes_familles.map((g, i) => {
        const sel = F.fap && g.code_famille === F.fap[0];
        return { name: g.famille, value: g.projets, code: g.code_famille,
          itemStyle: { color: F.fap ? (sel ? C.sel : "#B4BFCC") : PALETTE[i % PALETTE.length] } };
      }),
    }],
  }, [d, F.fap]);

  const colonnesFamilles = [
    { cle: "code_fap", titre: "FAP" },
    { cle: "libelle", titre: "Famille professionnelle" },
    { cle: "famille", titre: "Domaine" },
    { cle: "projets", titre: "Projets", num: true },
    { cle: "difficiles", titre: "Difficiles", num: true },
    { cle: "part_difficile", titre: "Part difficile", num: true, rendu: (x) => pct(x.part_difficile) },
    { cle: "saisonniers", titre: "Saisonniers", num: true },
    { cle: "part_saisonnier", titre: "Part saisonnière", num: true, rendu: (x) => pct(x.part_saisonnier) },
  ];
  const colonnesTerr = (cle, titre) => [
    { cle, titre: "Code" },
    { cle: "libelle", titre },
    { cle: "projets", titre: "Projets", num: true },
    { cle: "part_difficile", titre: "Part difficile", num: true, rendu: (x) => pct(x.part_difficile) },
    { cle: "saisonniers", titre: "Saisonniers", num: true },
    { cle: "part_saisonnier", titre: "Part saisonnière", num: true, rendu: (x) => pct(x.part_saisonnier) },
    { cle: "familles", titre: "Familles demandées", num: true },
  ];
  const clicFamille = (liste) => (p) => liste[p.dataIndex] && F.basculer("fap", liste[p.dataIndex].code_fap);

  return (
    <Box>
      <EnTete titre="Marché du travail" description="Projets de recrutement déclarés par les employeurs (enquête BMO 2026). Filtrez par territoire et par famille ; cliquez la carte, une barre ou une ligne pour filtrer." />
      <Etat charge={m.charge && !d} erreur={m.erreur}>
        {d && (
          <Stack spacing={4} opacity={m.charge ? 0.6 : 1} transition="opacity .2s">
            <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={4}>
              <Kpi accent={!libFap} selection={!!libFap} libelle={`Projets de recrutement ${d.annee}`} valeur={nombre(d.totaux.projets)}
                precision={`${d.territoire}${libFap ? ` · ${libFap}` : ""} · au moins (valeurs masquées exclues)`} source={d.source} />
              <Kpi selection={!!libFap} libelle="Projets jugés difficiles" valeur={pct(d.totaux.part_difficile)}
                precision={`${nombre(d.totaux.difficiles)} projets`} source={d.source} />
              <Kpi selection={!!libFap} libelle="Projets saisonniers" valeur={pct(d.totaux.part_saisonnier)}
                precision={`${nombre(d.totaux.saisonniers)} projets`} source={d.source} />
              <Kpi selection={!!libFap} libelle="Couverture" valeur={`${nombre(d.totaux.familles)} famille${d.totaux.familles > 1 ? "s" : ""}`}
                precision={`${nombre(d.totaux.departements)} départements · ${nombre(d.totaux.bassins)} bassins`} source={d.source} />
            </SimpleGrid>

            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1.1fr) minmax(0,0.9fr)" }} gap={4}>
              <Panneau titre="Part des projets difficiles par département" clic
                sousTitre={libFap ? `Famille ${libFap}` : "Toutes familles"} source={d.source}>
                <CarteFrance lignes={d.departements} champ="part_difficile" libelleValeur="Part difficile" format={pct}
                  codes={F.region ? d.departements.map((x) => x.code_departement) : undefined}
                  selection={[F.dep]} onClic={(c) => F.basculer("dep", c)} />
              </Panneau>
              <Panneau titre="Familles les plus en tension" clic
                sousTitre={`Part de projets difficiles, familles d'au moins ${d.seuil_tension} projets · ${d.territoire}`} source={d.source}>
                <Graphique option={barres(d.tension.slice(0, 12), "part_difficile", "Part difficile", C.rouge, F.fap, pct)} hauteur={420}
                  onClic={clicFamille(d.tension.slice(0, 12))}
                  vide={d.tension.length ? null : "Pas assez de projets sur ce territoire."} />
              </Panneau>
            </Grid>

            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "repeat(2, minmax(0,1fr))" }} gap={4}>
              <Panneau titre="Familles les plus demandées" sousTitre={`Projets totaux et projets difficiles · ${d.territoire}`} source={d.source} clic>
                <Graphique option={optVolume} hauteur={460} onClic={clicFamille(top)} />
              </Panneau>
              <Panneau titre="Familles les plus saisonnières" sousTitre={`Nombre de projets saisonniers (total annuel) · ${d.territoire}`} source={d.source} clic>
                <Graphique option={barres(d.saisonnieres.slice(0, 15), "saisonniers", "Projets saisonniers", C.orange, F.fap)} hauteur={460}
                  onClic={clicFamille(d.saisonnieres.slice(0, 15))} />
              </Panneau>
            </Grid>

            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "repeat(2, minmax(0,1fr))" }} gap={4}>
              <Panneau titre="Projets par grand domaine FAP" sousTitre={d.territoire} source={d.source} clic="Cliquer un domaine">
                <Graphique option={optFamilles} hauteur={380} onClic={(p) => p.data?.code && F.basculer("fap", p.data.code)} />
              </Panneau>
              <Panneau titre="Comparaison des régions" clic
                sousTitre={`France entière${libFap ? ` · ${libFap}` : ""} : projets difficiles et non difficiles`} source={d.source_france}>
                <Graphique option={optRegions} hauteur={380}
                  onClic={(p) => d.regions[p.dataIndex] && F.basculer("region", d.regions[p.dataIndex].code_region)} />
              </Panneau>
            </Grid>

            <Panneau titre="Détail" sousTitre="Cliquez une ligne pour filtrer" source={d.source}>
              <Tabs size="sm" isLazy>
                <TabList flexWrap="wrap" mb={3}>
                  <Tab>Familles ({d.familles.length})</Tab><Tab>Départements ({d.departements.length})</Tab><Tab>Bassins d'emploi ({d.bassins.length})</Tab>
                </TabList>
                <TabPanels>
                  <TabPanel p={0}><Tableau colonnes={colonnesFamilles} lignes={d.familles} placeholder="Rechercher une famille…"
                    estSelection={(x) => dansFap(F.fap, x.code_fap)} onLigne={(x) => F.basculer("fap", x.code_fap)} /></TabPanel>
                  <TabPanel p={0}><Tableau colonnes={colonnesTerr("code_departement", "Département")} lignes={d.departements}
                    estSelection={(x) => x.code_departement === F.dep} onLigne={(x) => F.basculer("dep", x.code_departement)} /></TabPanel>
                  <TabPanel p={0}><Tableau colonnes={colonnesTerr("code_bassin", "Bassin")} lignes={d.bassins} placeholder="Rechercher un bassin…" /></TabPanel>
                </TabPanels>
              </Tabs>
            </Panneau>

            {F.refs && <Comparaison refs={F.refs} />}
            <Limites limites={d.limites} />
            <Text fontSize="xs" color="discret">{nombre(d.totaux.lignes_masquees)} lignes BMO sur {nombre(d.totaux.lignes)} ont un nombre de projets masqué pour cette sélection.</Text>
          </Stack>
        )}
      </Etat>
    </Box>
  );
}
