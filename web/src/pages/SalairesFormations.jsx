import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Badge, Box, Flex, Grid, Select, SimpleGrid, Stack, Tab, TabList, TabPanel, TabPanels, Tabs, Text,
} from "@chakra-ui/react";
import { useApi } from "../api.js";
import { EnTete, Etat, Kpi, Limites, Panneau } from "../composants/base.jsx";
import Graphique, { C, CarteFrance, libellesMarques, marquer } from "../composants/Graphique.jsx";
import Tableau from "../composants/Tableau.jsx";
import { useFiltres, usePortee } from "../filtres.jsx";
import { date, euros, heures, nombre, pct } from "../format.js";

const court = (s, n = 40) => (s && s.length > n ? s.slice(0, n - 1) + "…" : s);
const barresH = (lignes, champ, couleur, fmt = nombre, nom = "", sel = () => false) => ({
  tooltip: { trigger: "axis", axisPointer: { type: "shadow" }, valueFormatter: fmt },
  grid: { right: 56 },
  xAxis: { type: "value", axisLabel: { formatter: fmt } },
  yAxis: { type: "category", inverse: true, axisLabel: libellesMarques(sel), data: lignes.map((x) => court(x.libelle ?? x.organisme)) },
  series: [{ name: nom, type: "bar", data: marquer(lignes.map((x) => x[champ]), sel), barWidth: 12, color: couleur,
    label: { show: true, position: "right", fontSize: 11, formatter: (p) => fmt(p.value) } }],
});
const colonnes = (lignes, champ, couleur, fmt = nombre, sel = () => false) => ({
  tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
  xAxis: { type: "category", data: lignes.map((x) => x.tranche) },
  yAxis: { type: "value" },
  series: [{ type: "bar", data: marquer(lignes.map((x) => x[champ]), sel, { attenuer: false }), color: couleur, barWidth: "60%",
    label: { show: true, position: "top", fontSize: 11, formatter: (p) => fmt(p.value) } }],
});

function Salaires({ F }) {
  const s = useApi("/salaires");
  const d = s.donnees;
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const estSel = (code) => !!F.fap && !!code && code.startsWith(F.fap);

  const histo = useMemo(() => {
    if (!d) return null;
    const pas = 250;
    const t = {};
    d.familles.forEach((f) => { const k = Math.floor(f.montant / pas) * pas; t[k] = (t[k] || 0) + 1; });
    const cles = Object.keys(t).map(Number).sort((x, y) => x - y);
    const lignes = [];
    for (let k = cles[0]; k <= cles[cles.length - 1]; k += pas) lignes.push({ k, tranche: `${nombre(k)}–${nombre(k + pas)} €`, n: t[k] || 0 });
    const tranchesSel = new Set(d.familles.filter((f) => estSel(f.code_fap)).map((f) => Math.floor(f.montant / pas) * pas));
    return colonnes(lignes, "n", C.brand, nombre, (i) => tranchesSel.has(lignes[i].k));
  }, [d, F.fap]); // eslint-disable-line react-hooks/exhaustive-deps

  const boites = useMemo(() => d && {
    tooltip: { trigger: "item", formatter: (p) => p.componentSubType === "boxplot"
      ? `<b>${p.name}</b><br/>Max ${euros(p.data.value[5])}<br/>3e quartile ${euros(p.data.value[4])}<br/>Médiane ${euros(p.data.value[3])}<br/>1er quartile ${euros(p.data.value[2])}<br/>Min ${euros(p.data.value[1])}<br/><span style="opacity:.7">Cliquer pour filtrer</span>`
      : "" },
    grid: { left: 8, right: 16, bottom: 8 },
    xAxis: { type: "value", axisLabel: { formatter: (v) => `${nombre(v)} €` }, min: "dataMin" },
    yAxis: { type: "category", inverse: true, data: d.boites.map((x) => court(x.famille, 34)),
      axisLabel: libellesMarques((i) => !!F.fap && d.boites[i].code_famille === F.fap[0]) },
    series: [{ type: "boxplot", boxWidth: [6, 14],
      data: d.boites.map((x) => {
        const sel = !!F.fap && x.code_famille === F.fap[0];
        return { value: [x.min, x.q1, x.mediane, x.q3, x.max],
          itemStyle: sel ? { color: "#C2ECEC", borderColor: C.sel, borderWidth: 2 }
            : { color: "#CFE5F5", borderColor: C.brand, opacity: F.fap ? 0.45 : 1 } };
      }) }],
  }, [d, F.fap]);

  if (!d) return <Etat charge={s.charge} erreur={s.erreur} />;
  const tri = [...d.familles];
  const haut = tri.slice(0, 10);
  const bas = tri.slice(-10).reverse();
  const choisie = d.familles.find((f) => f.code_fap === F.fap);
  const rang = choisie ? d.familles.indexOf(choisie) + 1 : null;
  const domaine = !choisie && F.fap ? d.boites.find((x) => x.code_famille === F.fap[0]) : null;
  const fa = d.familles.find((f) => f.code_fap === a) || choisie || d.familles[0];
  const fb = d.familles.find((f) => f.code_fap === b) || d.familles[d.familles.length - 1];
  const choix = (v, set) => (
    <Select size="sm" value={v || ""} onChange={(e) => set(e.target.value)} aria-label="Famille à comparer">
      {d.familles.map((f) => <option key={f.code_fap} value={f.code_fap}>{f.code_fap} · {f.libelle}</option>)}
    </Select>
  );
  const clic = (liste) => (p) => liste[p.dataIndex] && F.basculer("fap", liste[p.dataIndex].code_fap);
  return (
    <Stack spacing={4}>
      <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={4}>
        {choisie ? (
          <Kpi selection libelle={`Famille ${choisie.code_fap}`} valeur={euros(choisie.montant)}
            precision={`${choisie.libelle} · ${rang}e sur ${d.familles.length} · ${choisie.montant >= d.resume.mediane ? "+" : ""}${pct(Math.round(1000 * (choisie.montant - d.resume.mediane) / d.resume.mediane) / 10)} par rapport à la médiane`}
            source={d.source} />
        ) : domaine ? (
          <Kpi selection libelle={`Domaine ${domaine.code_famille}`} valeur={euros(domaine.mediane)}
            precision={`${domaine.famille} · médiane de ${domaine.n} familles, de ${euros(domaine.min)} à ${euros(domaine.max)}`} source={d.source} />
        ) : (
          <Kpi accent libelle="Salaire net médian" valeur={euros(d.resume.mediane)}
            precision="médiane des familles, par mois, 2023-2025 · choisissez une famille pour la situer" source={d.source} />
        )}
        <Kpi libelle="Du plus bas au plus haut" valeur={euros(d.resume.maximum)}
          precision={`le plus haut ; le plus bas : ${euros(d.resume.minimum)} (net médian par famille)`} source={d.source} />
        <Kpi libelle="Enregistrements" valeur={nombre(d.resume.enregistrements)}
          precision={`${nombre(d.resume.directs)} directs · ${nombre(d.resume.replis)} replis 341 → 228`} source={d.source} />
        <Kpi libelle="Familles FAP couvertes" valeur={nombre(d.resume.familles)}
          precision={d.par_niveau.map((n) => `niveau ${n.niveau} : ${nombre(n.enregistrements)}`).join(" · ")} source={d.source} />
      </SimpleGrid>
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "repeat(2, minmax(0,1fr))" }} gap={4}>
        <Panneau titre="10 familles les mieux rémunérées" sousTitre="Net médian mensuel, niveau FAP 228" source={d.source} clic>
          <Graphique option={barresH(haut, "montant", C.brand, euros, "", (i) => estSel(haut[i].code_fap))} hauteur={380} onClic={clic(haut)} />
        </Panneau>
        <Panneau titre="10 familles les moins rémunérées" sousTitre="Net médian mensuel, niveau FAP 228" source={d.source} clic>
          <Graphique option={barresH(bas, "montant", C.orange, euros, "", (i) => estSel(bas[i].code_fap))} hauteur={380} onClic={clic(bas)} />
        </Panneau>
      </Grid>
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,0.9fr) minmax(0,1.1fr)" }} gap={4}>
        <Panneau titre="Distribution des salaires" source={d.source}
          sousTitre={`Nombre de familles FAP par tranche de 250 € (${nombre(d.familles.length)} familles)${F.fap ? " · en turquoise : la sélection" : ""}`}>
          <Graphique option={histo} hauteur={360} />
        </Panneau>
        <Panneau titre="Salaires par grand domaine FAP" sousTitre="Boîtes : du minimum au maximum, avec quartiles et médiane des familles" source={d.source} clic="Cliquer un domaine">
          <Graphique option={boites} hauteur={Math.max(360, d.boites.length * 24 + 40)}
            onClic={(p) => d.boites[p.dataIndex] && F.basculer("fap", d.boites[p.dataIndex].code_famille)} />
        </Panneau>
      </Grid>
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "repeat(2, minmax(0,1fr))" }} gap={4}>
        <Panneau titre="Comparer deux familles" source={d.source}>
          <SimpleGrid columns={{ base: 1, md: 2 }} spacing={3}>
            {[[fa, (x) => setA(x)], [fb, (x) => setB(x)]].map(([f, set], i) => (
              <Box key={i}>
                {choix(f.code_fap, set)}
                <Text fontSize="2xl" fontWeight="600" color="titre" mt={3}>{euros(f.montant)}</Text>
                <Text fontSize="sm" color="discret">net médian mensuel · {f.periode}</Text>
                <Text fontSize="sm" color="discret">{f.famille}</Text>
                <Text fontSize="sm" color="discret">Méthode : {f.methode === "directe" ? "valeur directe" : "famille parente"}</Text>
              </Box>
            ))}
          </SimpleGrid>
          <Text fontSize="sm" mt={4}>Écart : <b>{euros(Math.abs(fa.montant - fb.montant))}</b> par mois
            ({pct(Math.round(1000 * Math.abs(fa.montant - fb.montant) / Math.min(fa.montant, fb.montant)) / 10)}).</Text>
        </Panneau>
        <Panneau titre="Métiers pilotes" sousTitre="Salaire de leur famille FAP par défaut" source={d.source} clic="Cliquer pour sélectionner">
          <Tableau recherche={false} parPage={8} lignes={d.pilotes} estSelection={(x) => x.code_rome === F.metier}
            onLigne={(x) => F.basculer("metier", x.code_rome)} colonnes={[
              { cle: "libelle", titre: "Métier" }, { cle: "code_fap", titre: "FAP" },
              { cle: "montant", titre: "Net médian", num: true, rendu: (x) => euros(x.montant) },
            ]} />
        </Panneau>
      </Grid>
      <Limites limites={d.limites} />
    </Stack>
  );
}

function Formations({ F }) {
  const f = useApi("/formations", { code_rome: F.metier, code_departement: F.dep, code_region: F.region });
  const d = f.donnees;
  if (!d) return <Etat charge={f.charge} erreur={f.erreur} />;
  const filtre = [F.metier && F.libelle("metier"), d.territoire].filter(Boolean).join(" · ");
  const modalites = {
    tooltip: { trigger: "item", formatter: (p) => `${p.name} : ${nombre(p.value)} (${pct(p.percent)})` },
    legend: { bottom: 0 },
    series: [{ type: "pie", radius: ["55%", "80%"], center: ["50%", "45%"], label: { show: false },
      data: [{ name: "À distance possible", value: d.resume.a_distance, itemStyle: { color: C.cyan } },
             { name: "Présentiel uniquement", value: d.resume.formations - d.resume.a_distance, itemStyle: { color: C.clair } }] }],
  };
  const metiers = d.par_metier.slice(0, 15);
  const depsSel = F.dep ? [F.dep] : F.region ? d.par_departement.filter((x) => x.code_region === F.region).map((x) => x.code_departement) : [];
  return (
    <Stack spacing={4} opacity={f.charge ? 0.6 : 1} transition="opacity .2s">
      <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={4}>
        <Kpi accent={!F.metier && !F.region} selection={!!(F.metier || F.region)} libelle="Formations référencées" valeur={nombre(d.resume.formations)}
          precision={`${filtre} · ${nombre(d.resume.metiers)} métiers couverts`} source={d.source} />
        <Kpi libelle="Organismes" valeur={nombre(d.resume.organismes)} precision={`extraction du ${date(d.resume.date_extraction)}`} source={d.source} />
        <Kpi libelle="Prix médian" valeur={euros(d.resume.prix_median)} precision={`durée médiane ${heures(d.resume.heures_median)}`} source={d.source} />
        <Kpi libelle="À distance possible" valeur={pct(d.resume.part_distance)}
          precision={`${nombre(d.resume.sans_departement)} sans département · ${nombre(d.resume.sans_duree)} sans durée`} source={d.source} />
      </SimpleGrid>
      {d.resume.formations === 0 && (
        <Text fontSize="sm" color="discret">Aucune formation pour cette sélection : l'extrait ne couvre que les métiers pilotes et les métiers liés.</Text>
      )}
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1.1fr) minmax(0,0.9fr)" }} gap={4}>
        <Panneau titre="Formations par métier" sousTitre={d.territoire} source={d.source} clic>
          <Graphique option={barresH(metiers, "formations", C.brand, nombre, "", (i) => metiers[i].code_rome === F.metier)} hauteur={440}
            onClic={(p) => metiers[p.dataIndex] && F.basculer("metier", metiers[p.dataIndex].code_rome)}
            vide={metiers.length ? null : "Aucune formation."} />
        </Panneau>
        <Panneau titre="Formations par département" clic
          sousTitre={`${F.metier ? F.libelle("metier") : "Tous les métiers"} · toute la France ; la sélection est entourée`} source={{ ...d.source, territoire: "France entière" }}>
          <CarteFrance lignes={d.par_departement} champ="formations" libelleValeur="Formations" hauteur={420}
            selection={depsSel} onClic={(c) => F.basculer("dep", c)} />
        </Panneau>
      </Grid>
      <Grid templateColumns={{ base: "minmax(0,1fr)", lg: "repeat(3, minmax(0,1fr))" }} gap={4}>
        <Panneau titre="Durée des formations" sousTitre="Nombre de formations par tranche d'heures" source={d.source}>
          <Graphique option={colonnes(d.durees, "n", C.cyan)} hauteur={280} />
        </Panneau>
        <Panneau titre="Prix des formations" sousTitre="Nombre de formations par tranche de prix (€ TTC)" source={d.source}>
          <Graphique option={colonnes(d.prix, "n", C.orange)} hauteur={280} />
        </Panneau>
        <Panneau titre="Modalités" source={d.source}>
          <Graphique option={modalites} hauteur={280} />
        </Panneau>
      </Grid>
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,0.8fr) minmax(0,1.2fr)" }} gap={4}>
        <Panneau titre="Principaux organismes" sousTitre={filtre} source={d.source}>
          <Graphique option={barresH(d.organismes, "formations", C.violet)} hauteur={440} vide={d.organismes.length ? null : "Aucun organisme."} />
        </Panneau>
        <Panneau titre="Analyse par métier" source={d.source} clic="Cliquer pour sélectionner">
          <Tableau parPage={10} lignes={d.par_metier} placeholder="Rechercher un métier…" estSelection={(x) => x.code_rome === F.metier}
            onLigne={(x) => F.basculer("metier", x.code_rome)} colonnes={[
              { cle: "libelle", titre: "Métier", rendu: (x) => <Flex gap={2} wrap="wrap"><Text>{x.libelle}</Text>{x.pilote && <Badge colorScheme="brand">pilote</Badge>}</Flex> },
              { cle: "formations", titre: "Formations", num: true },
              { cle: "organismes", titre: "Organismes", num: true },
              { cle: "a_distance", titre: "À distance", num: true },
              { cle: "prix_median", titre: "Prix médian", num: true, rendu: (x) => euros(x.prix_median) },
              { cle: "heures_median", titre: "Durée médiane", num: true, rendu: (x) => heures(x.heures_median) },
            ]} />
        </Panneau>
      </Grid>
      <Panneau titre="Catalogue des formations" source={d.source}
        sousTitre={`${nombre(d.catalogue_total)} formations · ${filtre}${d.catalogue_total > 500 ? " (500 premières affichées)" : ""} · réglez métier et territoire dans les filtres`}>
        <Tableau parPage={10} lignes={d.catalogue} placeholder="Rechercher une formation ou un organisme…" colonnes={[
          { cle: "numero_formation", titre: "N°" },
          { cle: "intitule", titre: "Intitulé" },
          { cle: "organisme", titre: "Organisme", rendu: (x) => x.organisme || "—" },
          { cle: "metiers", titre: "Métiers", rendu: (x) => x.metiers || "—" },
          { cle: "code_departement", titre: "Dép.", rendu: (x) => x.code_departement || "—" },
          { cle: "heures", titre: "Durée", num: true, rendu: (x) => heures(x.heures) },
          { cle: "prix_ttc", titre: "Prix TTC", num: true, rendu: (x) => euros(x.prix_ttc) },
          { cle: "a_distance", titre: "Distance", tri: (x) => +x.a_distance, rendu: (x) => (x.a_distance ? "Oui" : "Non") },
        ]} />
      </Panneau>
      <Limites limites={d.limites} />
    </Stack>
  );
}

const SITUATIONS = {
  demande_elevee_offre_elevee: ["Demande élevée · offre élevée", "green", "Marché avec offre de formation référencée"],
  demande_elevee_offre_faible: ["Demande élevée · offre faible", "red", "Couverture de formation à examiner"],
  demande_faible_offre_elevee: ["Demande faible · offre élevée", "brand", "Offre importante par rapport à la demande observée"],
  demande_faible_offre_faible: ["Demande faible · offre faible", "gray", "Activité et offre peu représentées"],
};

function Adequation({ F }) {
  const a = useApi("/adequation", { code_region: F.region });
  const d = a.donnees;
  const option = useMemo(() => d && {
    tooltip: { formatter: (p) => `<b>${p.data.value[2]}</b><br/>Projets : ${nombre(p.data.value[0])}<br/>Formations : ${nombre(p.data.value[1])}<br/><span style="opacity:.7">Cliquer pour sélectionner</span>` },
    grid: { left: 16, right: 48, top: 24, bottom: 24 },
    xAxis: { type: "value", name: `Projets de recrutement (${d.territoire})`, nameLocation: "middle", nameGap: 30 },
    yAxis: { type: "value", name: "Formations", nameLocation: "middle", nameGap: 40 },
    series: [{
      type: "scatter",
      data: d.metiers.map((m) => {
        const sel = m.code_rome === F.metier;
        return { value: [m.projets ?? 0, m.formations, m.libelle, m.code_rome], symbolSize: sel ? 24 : 16,
          itemStyle: { color: sel ? C.sel : C.brand, opacity: F.metier && !sel ? 0.45 : 1, borderColor: "#fff", borderWidth: sel ? 2 : 0 } };
      }),
      label: { show: true, position: "right", fontSize: 11, formatter: (p) => court(p.data.value[2], 22) },
      markLine: { silent: true, symbol: "none", lineStyle: { type: "dashed", color: C.gris },
        label: { formatter: "médiane", fontSize: 10 },
        data: [{ xAxis: d.seuil_demande }, { yAxis: d.seuil_offre }] },
    }],
  }, [d, F.metier]);
  if (!d) return <Etat charge={a.charge} erreur={a.erreur} />;
  return (
    <Stack spacing={4} opacity={a.charge ? 0.6 : 1} transition="opacity .2s">
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1.1fr) minmax(0,0.9fr)" }} gap={4}>
        <Panneau titre="Matrice demande / offre de formation" sousTitre={`Métiers pilotes · ${d.territoire} ; lignes pointillées : médianes`} source={d.sources.bmo} clic="Cliquer un point">
          <Graphique option={option} hauteur={420} onClic={(p) => p.data?.value && F.basculer("metier", p.data.value[3])} />
        </Panneau>
        <Panneau titre="Les quatre situations" sousTitre={d.territoire}>
          <Stack spacing={3}>
            {Object.entries(SITUATIONS).map(([k, [titre, couleur, sens]]) => {
              const liste = d.metiers.filter((m) => m.situation === k);
              return (
                <Box key={k} borderLeftWidth="3px" borderColor={`${couleur}.400`} pl={3}>
                  <Text fontWeight="600" fontSize="sm">{titre} <Badge ml={1}>{liste.length}</Badge></Text>
                  <Text fontSize="xs" color="discret">{sens}</Text>
                  <Flex gap={1.5} mt={1.5} wrap="wrap">
                    {liste.map((m) => (
                      <Box key={m.code_rome} as="button" type="button" fontSize="xs" px={2} py={0.5} borderRadius="4px" borderWidth="1px"
                        borderColor={m.code_rome === F.metier ? "selection" : "bordure"}
                        bg={m.code_rome === F.metier ? "selectionFond" : "surface2"}
                        onClick={() => F.basculer("metier", m.code_rome)}>{m.libelle}</Box>
                    ))}
                    {!liste.length && <Text fontSize="sm">—</Text>}
                  </Flex>
                </Box>
              );
            })}
          </Stack>
        </Panneau>
      </Grid>
      <Panneau titre="Écarts par métier" source={d.sources.formations} clic="Cliquer pour sélectionner">
        <Tableau recherche={false} lignes={d.metiers} estSelection={(x) => x.code_rome === F.metier}
          onLigne={(x) => F.basculer("metier", x.code_rome)} colonnes={[
            { cle: "libelle", titre: "Métier" }, { cle: "code_fap", titre: "FAP" },
            { cle: "projets", titre: "Projets", num: true }, { cle: "part_difficile", titre: "Part difficile", num: true, rendu: (x) => pct(x.part_difficile) },
            { cle: "saisonniers", titre: "Saisonniers", num: true },
            { cle: "formations", titre: "Formations", num: true },
            { cle: "par_projet", titre: "Formations / projet", num: true, rendu: (x) => (x.par_projet === null ? "n.d." : nombre(x.par_projet)) },
            { cle: "situation", titre: "Situation", rendu: (x) => <Badge colorScheme={SITUATIONS[x.situation][1]}>{SITUATIONS[x.situation][0]}</Badge> },
          ]} />
      </Panneau>
      <Limites limites={d.limites} />
    </Stack>
  );
}

const ONGLETS = ["salaires", "formations", "adequation"];
const NATIONAL = "les salaires Dares sont nationaux";
const PORTEES = {
  salaires: { fap: true, metier: true, region: NATIONAL, dep: NATIONAL },
  formations: { metier: true, region: true, dep: true, fap: "l'offre de formation est reliée aux métiers, pas aux familles" },
  adequation: { region: true, metier: true, dep: "la comparaison se fait par région", fap: "la comparaison porte sur les 8 métiers pilotes" },
};

export default function SalairesFormations() {
  const F = useFiltres();
  const [params, setParams] = useSearchParams();
  const onglet = Math.max(0, ONGLETS.indexOf(params.get("onglet") || "salaires"));
  usePortee(PORTEES[ONGLETS[onglet]]);
  const changerOnglet = (i) => setParams((a) => { const n = new URLSearchParams(a); n.set("onglet", ONGLETS[i]); return n; }, { replace: true });
  return (
    <Box>
      <EnTete titre="Salaires et formations" description="Rémunérations par famille professionnelle, offre de formation, et comparaison entre la demande et l'offre. Les filtres actifs s'appliquent selon l'onglet ; cliquez barres, points et lignes pour filtrer." />
      <Tabs index={onglet} onChange={changerOnglet} isLazy>
        <TabList flexWrap="wrap">
          <Tab>Salaires</Tab><Tab>Formations</Tab><Tab>Adéquation emploi-formation</Tab>
        </TabList>
        <TabPanels>
          <TabPanel><Salaires F={F} /></TabPanel>
          <TabPanel><Formations F={F} /></TabPanel>
          <TabPanel><Adequation F={F} /></TabPanel>
        </TabPanels>
      </Tabs>
    </Box>
  );
}
