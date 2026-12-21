import { useEffect, useMemo, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import {
  Badge, Box, Flex, FormControl, FormLabel, Grid, SimpleGrid, Stack, Text, Wrap, WrapItem,
} from "@chakra-ui/react";
import { useApi } from "../api.js";
import { EnTete, Etat, Jauge, Kpi, Limites, Panneau, Source } from "../composants/base.jsx";
import Graphique, { C } from "../composants/Graphique.jsx";
import { ChoixMetier } from "../composants/BarreFiltres.jsx";
import { Carte } from "../composants/base.jsx";
import { useFiltres, usePortee } from "../filtres.jsx";
import Tableau from "../composants/Tableau.jsx";
import { euros, heures, nombre } from "../format.js";

function Liste({ titre, elements, couleur, vide, badge }) {
  return (
    <Box minW={0}>
      <Text fontWeight="600" fontSize="sm" mb={2}>{titre} <Text as="span" color="discret">({nombre(elements.length)})</Text></Text>
      <Stack spacing={1.5} maxH="360px" overflowY="auto" pr={1}>
        {elements.map((e) => (
          <Flex key={e.code_ogr} gap={2} align="flex-start" fontSize="sm" borderLeftWidth="3px" borderColor={couleur} pl={2}>
            <Text flex="1" minW={0}>{e.libelle}</Text>
            {badge && badge(e)}
          </Flex>
        ))}
        {!elements.length && <Text fontSize="sm" color="discret">{vide}</Text>}
      </Stack>
    </Box>
  );
}

function Comparaison({ source, cible }) {
  const c = useApi(cible ? `/mobilite/${source}/${cible}` : null);
  if (!cible) return null;
  return (
    <Etat charge={c.charge} erreur={c.erreur}>
      {c.donnees && (() => {
        const d = c.donnees;
        return (
          <Panneau titre={`${d.source.libelle} → ${d.cible.libelle}`}
            sousTitre={d.passerelle_rome ? `Passerelle n° ${d.passerelle_rome} du ROME` : "Hors des passerelles du ROME : vraie reconversion"}
            source={d.sources.rome}>
            <SimpleGrid columns={{ base: 2, md: 4 }} spacing={4} mb={5}>
              <Box><Text fontSize="3xl" fontWeight="600" color="accent">{d.proximite ? `${d.proximite.score}` : "n.d."}<Text as="span" fontSize="md" color="discret"> / 100</Text></Text>
                <Text fontSize="xs" color="discret">proximité de compétences</Text></Box>
              <Box><Text fontSize="2xl" fontWeight="700">{nombre(d.communes.length)}</Text><Text fontSize="xs" color="discret">compétences communes</Text></Box>
              <Box><Text fontSize="2xl" fontWeight="700">{nombre(d.a_acquerir.length)}</Text><Text fontSize="xs" color="discret">à acquérir (dont {nombre(d.a_acquerir.filter((x) => x.proche).length)} proches)</Text></Box>
              <Box><Text fontSize="2xl" fontWeight="700">{nombre(d.nb_formations)}</Text><Text fontSize="xs" color="discret">formations pour le métier visé</Text></Box>
            </SimpleGrid>
            <Grid templateColumns={{ base: "minmax(0,1fr)", lg: "repeat(3, minmax(0,1fr))" }} gap={5}>
              <Liste titre="À acquérir" elements={d.a_acquerir} couleur="red.500" vide="Aucune."
                badge={(e) => (<Flex gap={1} flexShrink={0}>{e.principale && <Badge colorScheme="red" variant="subtle">principale</Badge>}
                  {e.proche && <Badge colorScheme="green" variant="subtle">proche</Badge>}</Flex>)} />
              <Liste titre="Communes" elements={d.communes} couleur="green.500" vide="Aucune compétence en commun." />
              <Liste titre="Propres au métier d'origine" elements={d.seulement_origine} couleur="ardoise.300" vide="Aucune." />
            </Grid>
            <Text fontSize="xs" color="discret" mt={3}>« Proche » : une compétence de la même macro-compétence existe dans le métier d'origine.</Text>
            {d.formations.length > 0 && (
              <Box mt={5}>
                <Text fontWeight="600" fontSize="sm" mb={2}>Formations pour {d.cible.libelle}</Text>
                <Tableau recherche={false} parPage={6} lignes={d.formations} colonnes={[
                  { cle: "intitule", titre: "Formation" },
                  { cle: "organisme", titre: "Organisme", rendu: (x) => x.organisme || "—" },
                  { cle: "code_departement", titre: "Dép.", rendu: (x) => x.code_departement || (x.a_distance ? "À distance" : "—") },
                  { cle: "heures", titre: "Durée", num: true, rendu: (x) => heures(x.heures) },
                  { cle: "prix_ttc", titre: "Prix", num: true, rendu: (x) => euros(x.prix_ttc) },
                ]} />
                <Source source={d.sources.formations} mt={2} />
              </Box>
            )}
          </Panneau>
        );
      })()}
    </Etat>
  );
}

export default function Mobilite() {
  const F = useFiltres();
  usePortee({ metier: true, fap: "les passerelles relient des métiers, pas des familles",
    region: "les passerelles du ROME sont nationales", dep: "les passerelles du ROME sont nationales" });
  const [params, setParams] = useSearchParams();
  const rome = F.metier;
  const cible = params.get("cible") || "";
  const p = useApi(rome ? `/mobilite/${rome}` : null);
  // La cible est propre à cette page ; le métier de départ est le filtre commun.
  // Une seule écriture de l'adresse par action (deux écritures dans le même clic s'écraseraient).
  const changer = (v) => {
    if ("rome" in v) F.regler({ metier: v.rome });
    else if ("cible" in v) setParams((a) => { const n = new URLSearchParams(a); v.cible ? n.set("cible", v.cible) : n.delete("cible"); return n; }, { replace: true });
  };
  // Nouveau métier de départ : la comparaison précédente n'a plus de sens.
  const romePrecedent = useRef(rome);
  useEffect(() => {
    if (romePrecedent.current !== rome && cible) changer({ cible: "" });
    romePrecedent.current = rome;
  }, [rome]); // eslint-disable-line react-hooks/exhaustive-deps
  const d = p.donnees;
  const tous = F.refs?.metiers;

  const optReseau = useMemo(() => {
    if (!d) return null;
    const couleur = (s) => (s === null || s === undefined ? C.gris : s >= 70 ? C.vert : s >= 50 ? C.brand : C.orange);
    const noeuds = [{ id: d.origine.code_rome, name: d.origine.libelle, symbolSize: 46, x: 0, y: 0, fixed: true,
      itemStyle: { color: C.marine, borderColor: "#fff", borderWidth: 2 }, label: { show: true, fontWeight: 600 } }];
    const n = d.sortantes.length;
    d.sortantes.forEach((s, i) => {
      const a = (2 * Math.PI * i) / Math.max(n, 1);
      noeuds.push({ id: s.code_rome, name: s.libelle, value: s.proximite?.score, symbolSize: 18 + (s.proximite?.score ?? 0) / 5,
        x: Math.cos(a) * 300, y: Math.sin(a) * 220,
        itemStyle: { color: couleur(s.proximite?.score), ...(s.code_rome === cible ? { borderColor: C.sel, borderWidth: 4 } : {}) } });
    });
    return {
      tooltip: { formatter: (x) => (x.dataType === "node" ? `${x.data.name}${x.data.value !== undefined ? `<br/>Proximité : ${x.data.value} / 100` : ""}` : "") },
      series: [{
        type: "graph", layout: "none", roam: true, data: noeuds, top: 30, bottom: 30, left: 90, right: 90,
        links: d.sortantes.map((s) => ({ source: d.origine.code_rome, target: s.code_rome,
          lineStyle: { width: s.code_rome === cible ? 4 : Math.max(1, 5 - s.ordre / 4), opacity: s.code_rome === cible ? 0.9 : 0.5,
            color: s.code_rome === cible ? C.sel : C.gris } })),
        label: { show: true, position: "right", fontSize: 11, formatter: (x) => (x.name.length > 28 ? x.name.slice(0, 27) + "…" : x.name) },
        emphasis: { focus: "adjacency" },
      }],
    };
  }, [d, cible]);

  return (
    <Box>
      <EnTete titre="Mobilité professionnelle" description="Les passerelles du ROME depuis le métier choisi dans les filtres, et la comparaison des compétences avec un métier visé. Cliquez un métier du réseau pour comparer." />
      {!rome && (
        <Carte>
          <Text fontWeight="600" color="titre">Choisissez un métier de départ</Text>
          <Text fontSize="sm" color="discret" mb={3}>Avec le filtre « Métier » en haut, ou ici :</Text>
          {tous && <ChoixMetier id="depart" metiers={tous} valeur="" largeur="420px" onChoix={(c) => c && changer({ rome: c, cible: "" })} />}
        </Carte>
      )}
      <Etat charge={p.charge && !d} erreur={p.erreur}>
        {d && (
          <Stack spacing={4} opacity={p.charge ? 0.6 : 1}>
            <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={4}>
              <Kpi accent libelle="Passerelles depuis ce métier" valeur={nombre(d.sortantes.length)} precision={d.origine.libelle} source={d.source} />
              <Kpi libelle="Métiers qui y mènent" valeur={nombre(d.entrantes.length)} source={d.source} />
              <Kpi libelle="Passerelles du référentiel" valeur={nombre(d.stats.passerelles)}
                precision={`${nombre(d.stats.origines)} métiers d'origine · ${nombre(d.stats.destinations)} de destination`} source={d.source} />
              <Kpi libelle="Proximité moyenne" valeur={d.sortantes.length ? `${Math.round(d.sortantes.reduce((s, x) => s + (x.proximite?.score ?? 0), 0) / d.sortantes.length)} / 100` : "n.d."}
                precision="avec les métiers de destination" source={d.source} />
            </SimpleGrid>
            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1fr) minmax(0,1fr)" }} gap={4}>
              <Panneau titre="Réseau des passerelles" clic="Cliquer pour comparer" sousTitre="Vert : proximité ≥ 70 · bleu : 50 à 69 · orange : moins de 50" source={d.source}>
                <Graphique option={optReseau} hauteur={440} onClic={(x) => x.dataType === "node" && x.data.id !== rome && changer({ cible: x.data.id })} />
              </Panneau>
              <Panneau titre="Métiers de destination" clic="Cliquer pour comparer" sousTitre="Passerelles du ROME depuis ce métier" source={d.source}>
                <Tableau recherche={false} parPage={8} lignes={d.sortantes} onLigne={(x) => changer({ cible: x.code_rome })}
                  estSelection={(x) => x.code_rome === cible} colonnes={[
                  { cle: "ordre", titre: "Ordre", num: true },
                  { cle: "libelle", titre: "Métier", rendu: (x) => <Box><Text>{x.libelle}</Text><Text fontSize="xs" color="discret">{x.code_rome} · {x.libelle_domaine}</Text></Box> },
                  { cle: "proximite", titre: "Proximité", num: true, tri: (x) => x.proximite?.score,
                    rendu: (x) => <Flex align="center" gap={2} justify="flex-end"><Box w="70px"><Jauge valeur={x.proximite?.score} /></Box><Text w="28px">{x.proximite?.score ?? "n.d."}</Text></Flex> },
                  { cle: "formations", titre: "Formations", num: true },
                ]} />
              </Panneau>
            </Grid>
            {tous && (
              <FormControl>
                <FormLabel htmlFor="cible">Ou comparer avec un autre métier (reconversion)</FormLabel>
                <ChoixMetier id="cible" metiers={tous} valeur={cible} largeur="420px" onChoix={(c) => changer({ cible: c })} />
              </FormControl>
            )}
            {cible ? <Comparaison source={rome} cible={cible} /> : (
              <Text color="discret" fontSize="sm">Choisissez un métier de destination pour comparer les compétences.</Text>
            )}
            {d.entrantes.length > 0 && (
              <Panneau titre="Métiers qui mènent à celui-ci" clic="Cliquer pour en partir">
                <Wrap>{d.entrantes.map((e) => <WrapItem key={e.code_rome}>
                  <Box as="button" type="button" fontSize="xs" fontWeight="500" px={2.5} py={1} borderRadius="6px" borderWidth="1px"
                    borderColor="bordure" bg="surface2" _hover={{ borderColor: "accent", color: "accent" }}
                    onClick={() => changer({ rome: e.code_rome, cible: "" })}>{e.libelle}</Box></WrapItem>)}</Wrap>
              </Panneau>
            )}
            <Limites limites={d.limites} />
          </Stack>
        )}
      </Etat>
    </Box>
  );
}
