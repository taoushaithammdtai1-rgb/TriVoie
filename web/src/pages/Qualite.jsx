import { useMemo } from "react";
import { Badge, Box, Grid, Link, SimpleGrid, Stack, Text } from "@chakra-ui/react";
import { useApi } from "../api.js";
import { EnTete, Etat, Kpi, Limites, Panneau } from "../composants/base.jsx";
import Graphique from "../composants/Graphique.jsx";
import Tableau from "../composants/Tableau.jsx";
import { date, dateHeure, nombre, pct } from "../format.js";
import { usePortee } from "../filtres.jsx";

export default function Qualite() {
  const tout = "la qualité porte sur l'ensemble de l'import";
  usePortee({ region: tout, dep: tout, fap: tout, metier: tout });
  const q = useApi("/qualite");
  const d = q.donnees;

  const optEtapes = useMemo(() => d && {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: { top: 0 }, grid: { top: 36 },
    xAxis: { type: "value", axisLabel: { formatter: (v) => nombre(v) } },
    yAxis: { type: "category", inverse: true, axisTick: { show: false }, data: d.journal.map((j) => j.etape) },
    series: [
      { name: "Chargées", type: "bar", stack: "l", data: d.journal.map((j) => j.chargees), color: "#1F7FBF", barWidth: 12 },
      { name: "Écartées", type: "bar", stack: "l", data: d.journal.map((j) => j.ecartees), color: "#C8424F", barWidth: 12 },
    ],
  }, [d]);

  const optSources = useMemo(() => d && {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    grid: { right: 60 },
    xAxis: { type: "value", axisLabel: { formatter: (v) => nombre(v) } },
    yAxis: { type: "category", inverse: true, axisTick: { show: false }, data: d.sources.filter((s) => s.lues).map((s) => s.source_id) },
    series: [{ name: "Lignes lues", type: "bar", data: d.sources.filter((s) => s.lues).map((s) => s.lues), color: "#0FA3A3", barWidth: 12,
      itemStyle: { borderRadius: [0, 4, 4, 0] }, label: { show: true, position: "right", fontSize: 11, formatter: (p) => nombre(p.value) } }],
  }, [d]);

  return (
    <Box>
      <EnTete titre="Qualité des données" description="D'où viennent les données, sous quelle licence, et ce que l'import a chargé ou écarté, avec la raison." />
      <Etat charge={q.charge} erreur={q.erreur}>
        {d && (
          <Stack spacing={4}>
            <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={4}>
              <Kpi accent libelle="Dernier import" valeur={dateHeure(d.totaux.dernier_import)}
                precision={`${nombre(d.totaux.etapes)} étapes · ${nombre(d.totaux.sources)} sources`} />
              <Kpi libelle="Lignes lues" valeur={nombre(d.totaux.lues)} precision={`${nombre(d.totaux.chargees)} chargées`} />
              <Kpi libelle="Taux de chargement" valeur={pct(d.totaux.taux_chargement)}
                precision={`taux de rejet ${pct(d.totaux.taux_rejet)} (${nombre(d.totaux.ecartees)} lignes)`} />
              <Kpi libelle="Licences à confirmer" valeur={`${nombre(d.totaux.licences_a_confirmer)} / ${nombre(d.totaux.sources)}`}
                precision="sources dont la licence reste à vérifier" />
            </SimpleGrid>

            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1.2fr) minmax(0,0.8fr)" }} gap={4}>
              <Panneau titre="Lignes chargées et écartées par étape">
                <Graphique option={optEtapes} hauteur={Math.max(380, d.journal.length * 26 + 60)} />
              </Panneau>
              <Panneau titre="Volume lu par source">
                <Graphique option={optSources} hauteur={380} />
                <Text fontWeight="600" fontSize="sm" mt={4} mb={2}>Anomalies ({d.anomalies.length})</Text>
                <Stack spacing={2}>
                  {d.anomalies.map((a) => (
                    <Box key={a.id} borderLeftWidth="3px" borderColor="red.400" pl={3}>
                      <Text fontSize="sm" fontWeight="500">{a.etape} · {a.alertes.join(", ")}</Text>
                      <Text fontSize="xs" color="discret">{a.raison || "Raison non précisée"}</Text>
                    </Box>
                  ))}
                  {!d.anomalies.length && <Text fontSize="sm" color="discret">Aucune étape au-dessus du seuil de {d.seuil_rejet} % de rejet.</Text>}
                </Stack>
              </Panneau>
            </Grid>

            <Panneau titre="Sources" sousTitre="Producteur, version, licence et volume traité">
              <Tableau parPage={12} lignes={d.sources} placeholder="Rechercher une source…" colonnes={[
                { cle: "source_id", titre: "Identifiant" },
                { cle: "nom", titre: "Jeu de données", rendu: (x) => (
                  <Box><Text>{x.url ? <Link href={x.url} isExternal color="accent">{x.nom}</Link> : x.nom}</Text>
                    <Text fontSize="xs" color="discret">{x.producteur}</Text></Box>) },
                { cle: "version", titre: "Version", rendu: (x) => x.version || "—" },
                { cle: "date_publication", titre: "Publication", rendu: (x) => (x.date_publication ? date(x.date_publication) : "—") },
                { cle: "licence_statut", titre: "Licence", rendu: (x) => (
                  <Box><Badge colorScheme={x.licence_statut === "verifiee" ? "green" : "orange"} textTransform="none">
                    {x.licence_statut === "verifiee" ? "vérifiée" : "à confirmer"}</Badge>
                    {x.licence && <Text fontSize="xs" color="discret" mt={1}>{x.licence}</Text>}</Box>) },
                { cle: "lues", titre: "Lignes lues", num: true },
                { cle: "taux_rejet", titre: "Rejet", num: true, rendu: (x) => pct(x.taux_rejet) },
              ]} />
            </Panneau>

            <Panneau titre="Journal du dernier import">
              <Tableau parPage={25} lignes={d.journal} placeholder="Rechercher une étape…" colonnes={[
                { cle: "id", titre: "N°", num: true },
                { cle: "etape", titre: "Étape" },
                { cle: "source_id", titre: "Source" },
                { cle: "lues", titre: "Lues", num: true },
                { cle: "chargees", titre: "Chargées", num: true },
                { cle: "ecartees", titre: "Écartées", num: true },
                { cle: "taux_rejet", titre: "Rejet", num: true, rendu: (x) => pct(x.taux_rejet) },
                { cle: "raison", titre: "Raison", rendu: (x) => <Text fontSize="xs" maxW="480px">{x.raison || "—"}</Text> },
              ]} />
            </Panneau>
            <Limites limites={d.limites} />
          </Stack>
        )}
      </Etat>
    </Box>
  );
}
