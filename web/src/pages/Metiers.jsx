import { useEffect, useMemo, useRef, useState } from "react";
import { Link as RouterLink, useLocation } from "react-router-dom";
import { Badge, Box, Button, Flex, Grid, Input, Select, SimpleGrid, Stack, Text } from "@chakra-ui/react";
import { useApi } from "../api.js";
import { Carte, EnTete, Etat, Kpi, Limites, Panneau, PastilleIcone } from "../composants/base.jsx";
import Graphique, { C, PALETTE, libellesMarques, marquer } from "../composants/Graphique.jsx";
import Tableau from "../composants/Tableau.jsx";
import { rechercheFiltres, useFiltres, usePortee } from "../filtres.jsx";
import { nombre, pct } from "../format.js";

const court = (s, n = 42) => (s && s.length > n ? s.slice(0, n - 1) + "…" : s);

// Résumé du métier filtré, avec les raccourcis vers les autres vues.
function MetierChoisi({ code, search }) {
  const f = useApi(`/metiers/${encodeURIComponent(code)}`);
  const m = f.donnees;
  if (!m) return <Etat charge={f.charge} erreur={f.erreur} />;
  return (
    <Carte borderColor="selection" borderLeftWidth="3px">
      <Flex gap={4} wrap="wrap" align="flex-start" justify="space-between">
        <Flex gap={3} minW={0} flex="1">
          <PastilleIcone nom="cible" couleur="selection" fond="selectionFond" />
          <Box minW={0}>
            <Text fontSize="11px" fontWeight="600" color="selection" textTransform="uppercase" letterSpacing="0.05em">Métier sélectionné</Text>
            <Text fontSize="lg" fontWeight="600" color="titre">{m.libelle}</Text>
            <Text fontSize="sm" color="discret">{m.code_rome} · {m.grand_domaine} › {m.libelle_domaine}</Text>
            <Flex gap={5} mt={3} wrap="wrap" fontSize="sm">
              <Text><b>{nombre(m.competences.length)}</b> compétences</Text>
              <Text><b>{nombre(m.mots_cles.length)}</b> mots-clés de CV</Text>
              <Text><b>{nombre(m.passerelles.sortantes)}</b> passerelles</Text>
              <Text><b>{nombre(m.formations)}</b> formations</Text>
              <Text>IA : <b>{m.rang_ia_pct === null ? "n.d." : `${nombre(Math.round(m.rang_ia_pct * 10) / 10)} / 100`}</b></Text>
              <Text>FAP : <b>{m.fap.find((x) => x.par_defaut)?.code_fap || "aucune"}</b></Text>
            </Flex>
          </Box>
        </Flex>
        <Flex gap={2} wrap="wrap">
          <Button as={RouterLink} to={{ pathname: `/metiers/${m.code_rome}`, search }} size="sm" variant="brand">Fiche complète</Button>
          <Button as={RouterLink} to={{ pathname: "/barometre", search }} size="sm" variant="lightBrand">Baromètre</Button>
          <Button as={RouterLink} to={{ pathname: "/mobilite", search }} size="sm" variant="lightBrand">Mobilité</Button>
        </Flex>
      </Flex>
    </Carte>
  );
}

function Catalogue({ F, gd, setGd, ancre }) {
  const { search } = useLocation();
  const qUrl = new URLSearchParams(search).get("q") || "";
  const [saisie, setSaisie] = useState(qUrl);
  const [q, setQ] = useState(qUrl);
  useEffect(() => { const t = setTimeout(() => setQ(saisie.trim()), 300); return () => clearTimeout(t); }, [saisie]);
  const l = useApi("/metiers", { q, grand_domaine: gd });
  // Filtre famille : seuls les métiers reliés à cette famille (ou à une famille de ce domaine).
  const lignes = useMemo(() => (l.donnees || []).filter((x) => !F.fap || (x.fap || "").split(", ").some((c) => c.startsWith(F.fap))),
    [l.donnees, F.fap]);
  const colonnes = [
    { cle: "code_rome", titre: "Code ROME" },
    { cle: "libelle", titre: "Métier", rendu: (x) => (
      <Flex gap={2} align="center" wrap="wrap"><Text>{x.libelle}</Text>{x.pilote && <Badge colorScheme="brand">pilote</Badge>}</Flex>) },
    { cle: "libelle_domaine", titre: "Domaine professionnel", rendu: (x) => `${x.code_domaine} · ${x.libelle_domaine}` },
    { cle: "fap", titre: "FAP", rendu: (x) => x.fap || "—" },
    { cle: "emploi_cadre", titre: "Cadre", tri: (x) => (x.emploi_cadre === null ? null : +x.emploi_cadre),
      rendu: (x) => (x.emploi_cadre === null ? "n.d." : x.emploi_cadre ? "Oui" : "Non") },
    { cle: "rang_ia_pct", titre: "IA (rang)", num: true, rendu: (x) => (x.rang_ia_pct === null ? "n.d." : nombre(x.rang_ia_pct)) },
    { cle: "competences", titre: "Compétences", num: true },
    { cle: "mots_cles", titre: "Mots-clés", num: true },
  ];
  return (
    <Panneau ref={ancre} titre="Catalogue des métiers" clic="Cliquer pour sélectionner"
      sousTitre={`Recherche par nom, code ROME, domaine ou mot-clé de CV${F.fap ? ` · famille ${F.libelle("fap")}` : ""}${gd ? ` · grand domaine ${gd}` : ""}`}>
      <Flex gap={3} mb={3} wrap="wrap">
        <Input value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="Ex. : comptable, M1607, Python, soudure…"
          maxW="360px" size="sm" h="38px" fontSize="sm" aria-label="Rechercher un métier" />
        <Select value={gd} onChange={(e) => setGd(e.target.value)} maxW="340px" size="sm" aria-label="Grand domaine"
          borderColor={gd ? "selection" : undefined}>
          <option value="">Tous les grands domaines</option>
          {F.refs?.grands_domaines.map((g) => <option key={g.code} value={g.code}>{g.code} · {g.libelle}</option>)}
        </Select>
      </Flex>
      <Etat charge={l.charge && !l.donnees} erreur={l.erreur}>
        {l.donnees && <Box opacity={l.charge ? 0.6 : 1}>
          <Tableau colonnes={colonnes} lignes={lignes} recherche={false} parPage={12}
            estSelection={(x) => x.code_rome === F.metier}
            onLigne={(x) => F.basculer("metier", x.code_rome)} vide="Aucun métier ne correspond à cette recherche." />
        </Box>}
      </Etat>
    </Panneau>
  );
}

export default function Metiers() {
  const F = useFiltres();
  const { search } = useLocation();
  usePortee({ metier: true, fap: true,
    region: "le référentiel ROME est national", dep: "le référentiel ROME est national" });
  const r = useApi("/metiers/resume");
  const d = r.donnees;
  const [gd, setGd] = useState("");
  const ancre = useRef(null);
  const choisirGd = (code) => {
    setGd((g) => (g === code ? "" : code));
    ancre.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const gdMetier = F.metier ? F.metier[0] : "";

  const optDomaines = useMemo(() => {
    if (!d) return null;
    const g = d.par_grand_domaine;
    const sel = (i) => g[i].code === gd || (!gd && g[i].code === gdMetier);
    return {
      tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
      legend: { top: 0 }, grid: { top: 32 },
      xAxis: { type: "value" },
      yAxis: { type: "category", inverse: true, axisLabel: libellesMarques(sel),
        data: g.map((x) => `${x.code} · ${court(x.libelle, 34)}`) },
      series: [
        { name: "Métiers cadres", type: "bar", stack: "m", data: marquer(g.map((x) => x.cadres), sel), color: C.brand, barWidth: 12 },
        { name: "Autres métiers", type: "bar", stack: "m", data: marquer(g.map((x) => x.metiers - x.cadres), sel, { couleur: "#9ED6D6" }), color: C.clair, barWidth: 12 },
      ],
    };
  }, [d, gd, gdMetier]);

  const optTreemap = useMemo(() => d && {
    tooltip: { formatter: (p) => `${p.treePathInfo.slice(1).map((x) => x.name).join(" › ")}<br/>${nombre(p.value)} métiers` },
    series: [{
      type: "treemap", roam: false, nodeClick: "zoomToNode", top: 28, left: 0, right: 0, bottom: 0,
      breadcrumb: { top: 0, left: 0, itemStyle: { color: "#EAF4FB", borderColor: "#CFE5F5", textStyle: { color: "#0B2545" } } },
      label: { fontSize: 11, overflow: "truncate", color: "#fff" }, upperLabel: { show: true, height: 22, fontSize: 11, color: "#fff" },
      levels: [
        { itemStyle: { borderColor: "transparent", borderWidth: 3, gapWidth: 3 } },
        { itemStyle: { borderColor: "rgba(255,255,255,.6)", borderWidth: 1, gapWidth: 1 }, colorSaturation: [0.35, 0.6] },
      ],
      data: d.par_grand_domaine.map((g, i) => ({
        name: `${g.code} · ${g.libelle}`, value: g.metiers,
        itemStyle: { color: g.code === gdMetier ? C.sel : PALETTE[i % PALETTE.length] },
        children: d.par_domaine.filter((x) => x.grand_domaine === g.code).map((x) => ({ name: `${x.code_domaine} · ${x.libelle_domaine}`, value: x.metiers })),
      })),
    }],
  }, [d, gdMetier]);

  const optTop = useMemo(() => d && {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { right: 40 },
    xAxis: { type: "value" },
    yAxis: { type: "category", inverse: true, data: d.top_competences.map((c) => court(c.libelle, 48)) },
    series: [{ name: "Métiers", type: "bar", data: d.top_competences.map((c) => c.metiers), barWidth: 12, color: C.brand,
      label: { show: true, position: "right", fontSize: 11 } }],
  }, [d]);

  return (
    <Box>
      <EnTete titre="Métiers et compétences" description="Le référentiel ROME 4.0 : classification des métiers, compétences et compétences partagées. Choisissez un métier dans les filtres ou dans le catalogue ; cliquez un grand domaine pour filtrer le catalogue." />
      <Etat charge={r.charge} erreur={r.erreur}>
        {d && (
          <Stack spacing={4}>
            {F.metier && <MetierChoisi code={F.metier} search={rechercheFiltres(search)} />}
            <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={4}>
              <Kpi accent libelle="Métiers référencés" valeur={nombre(d.metiers.metiers)}
                precision={`${nombre(d.par_grand_domaine.length)} grands domaines · ${nombre(d.metiers.domaines)} domaines`} source={d.source} />
              <Kpi libelle="Métiers cadres" valeur={pct(Math.round(1000 * d.metiers.cadres / d.metiers.metiers) / 10)}
                precision={`${nombre(d.metiers.cadres)} cadres · ${nombre(d.metiers.non_cadres)} non cadres · ${nombre(d.metiers.cadre_inconnu)} non renseignés`} source={d.source} />
              <Kpi libelle="Compétences" valeur={nombre(d.competences.total)}
                precision={`dont ${nombre(d.competences.macros)} macro-compétences · ${nombre(d.competences.moyenne_par_metier)} par métier en moyenne`} source={d.source} />
              <Kpi libelle="Liens avec les autres référentiels" valeur={`${nombre(d.metiers.avec_mots_cles)} métiers`}
                precision={`avec mots-clés de CV · ${nombre(d.metiers.avec_fap)} reliés à une FAP · ${nombre(d.metiers.avec_ia)} avec exposition IA`} source={d.source} />
            </SimpleGrid>

            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,0.9fr) minmax(0,1.1fr)" }} gap={4}>
              <Panneau titre="Métiers par grand domaine" sousTitre="Métiers cadres et autres" source={d.source} clic="Cliquer pour filtrer le catalogue">
                <Graphique option={optDomaines} hauteur={480} onClic={(p) => d.par_grand_domaine[p.dataIndex] && choisirGd(d.par_grand_domaine[p.dataIndex].code)} />
              </Panneau>
              <Panneau titre="Organisation du référentiel" sousTitre="Grands domaines et domaines professionnels. Cliquez pour zoomer." source={d.source}>
                <Graphique option={optTreemap} hauteur={480} onClic={() => {}} />
              </Panneau>
            </Grid>

            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1.1fr) minmax(0,0.9fr)" }} gap={4}>
              <Panneau titre="Les 20 compétences les plus répandues" sousTitre="Nombre de métiers qui citent la compétence" source={d.source}>
                <Graphique option={optTop} hauteur={560} />
              </Panneau>
              <Panneau titre="Compétences les plus transversales" sousTitre="Présentes dans le plus grand nombre de grands domaines : elles facilitent la mobilité" source={d.source}>
                <Tableau recherche={false} parPage={10} lignes={d.transversales} colonnes={[
                  { cle: "libelle", titre: "Compétence" },
                  { cle: "grands_domaines", titre: "Grands domaines", num: true },
                  { cle: "domaines", titre: "Domaines", num: true },
                  { cle: "metiers", titre: "Métiers", num: true },
                ]} />
                <SimpleGrid columns={2} spacing={3} mt={4}>
                  <Box><Text fontSize="xl" fontWeight="600" color="titre">{nombre(d.competences.uniques)}</Text>
                    <Text fontSize="xs" color="discret">compétences citées par un seul métier</Text></Box>
                  <Box><Text fontSize="xl" fontWeight="600" color="titre">{nombre(d.competences.liens_principaux)}</Text>
                    <Text fontSize="xs" color="discret">liens « cœur de métier » sur {nombre(d.competences.liens)}</Text></Box>
                </SimpleGrid>
              </Panneau>
            </Grid>

            <Catalogue F={F} gd={gd} setGd={setGd} ancre={ancre} />
            <Limites limites={d.limites} />
          </Stack>
        )}
      </Etat>
    </Box>
  );
}
