import { Link as RouterLink, useLocation } from "react-router-dom";
import {
  Badge, Box, Flex, Grid, Link, SimpleGrid, Stack, Text, Wrap, WrapItem,
} from "@chakra-ui/react";
import { useApi } from "../api.js";
import { Carte, EnTete, Etat, Jauge, Kpi, Limites, Panneau, Source } from "../composants/base.jsx";
import Graphique, { C, CarteFrance, libellesMarques, marquer } from "../composants/Graphique.jsx";
import Icone from "../composants/Icones.jsx";
import { rechercheFiltres, useFiltres, usePortee } from "../filtres.jsx";
import { euros, heures, nombre, pct } from "../format.js";
import { DEGRADE } from "../theme.js";

// Sans métier choisi : les métiers pilotes en cartes cliquables (ceux de la famille filtrée d'abord).
function Choisir({ F }) {
  const pilotes = F.refs?.metiers.filter((m) => m.pilote) || [];
  const tri = [...pilotes].sort((a, b) => (F.fap && b.code_fap?.startsWith(F.fap)) - (F.fap && a.code_fap?.startsWith(F.fap)));
  return (
    <Panneau titre="Choisissez un métier" sousTitre="Les huit métiers pilotes sont reliés à une famille FAP : demande, salaire et formations disponibles. Les 1 923 métiers du ROME sont accessibles par le filtre « Métier » en haut.">
      <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={3}>
        {tri.map((m) => {
          const dansFap = F.fap && m.code_fap?.startsWith(F.fap);
          return (
            <Flex key={m.code_rome} as="button" type="button" textAlign="left" direction="column" gap={1} p={4}
              borderRadius="10px" borderWidth="1px" borderColor={dansFap ? "selection" : "bordure"}
              bg={dansFap ? "selectionFond" : "surface"} _hover={{ borderColor: "accent", boxShadow: "haute" }}
              transition="all .15s" onClick={() => F.regler({ metier: m.code_rome })}>
              <Text fontSize="xs" color="discret">{m.code_rome} · famille {m.code_fap}</Text>
              <Text fontWeight="600" color="titre" fontSize="sm" lineHeight="1.35">{m.libelle}</Text>
              <Flex align="center" gap={1} fontSize="xs" color="accent" fontWeight="600" mt={1}>Voir le baromètre <Icone nom="fleche" taille={13} /></Flex>
            </Flex>
          );
        })}
      </SimpleGrid>
    </Panneau>
  );
}

function Bandeau({ b, F }) {
  const m = b.metier;
  const pastilles = [
    m.code_rome, m.libelle_domaine,
    m.emploi_cadre === true ? "Emploi cadre" : m.emploi_cadre === false ? "Emploi non cadre" : null,
    b.fap ? `Famille ${b.fap.code_fap} · ${b.fap.libelle}` : "Sans famille FAP",
  ].filter(Boolean);
  return (
    <Box bg={DEGRADE} borderRadius="carte" px={{ base: 5, md: 8 }} py={{ base: 5, md: 6 }} color="white" position="relative" overflow="hidden">
      <Box position="absolute" right={{ base: "-80px", md: "24px" }} top="50%" transform="translateY(-50%)" opacity={0.12} pointerEvents="none">
        <svg width="220" height="160" viewBox="0 0 40 40" aria-hidden="true">
          <path d="M2 6c10 0 12 14 20 14M2 20h20M2 34c10 0 12-14 20-14M22 20h16" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
        </svg>
      </Box>
      <Flex align="center" gap={2} fontSize="xs" fontWeight="600" textTransform="uppercase" letterSpacing="0.08em" color="turquoise.300">
        <Icone nom="carte" taille={14} />{b.territoire}{F.dep ? ` · ${F.libelle("dep")} en évidence` : ""}
      </Flex>
      <Text as="h2" fontSize={{ base: "22px", md: "28px" }} fontWeight="600" lineHeight="1.2" mt={2} maxW="760px" position="relative">
        {m.libelle}</Text>
      <Wrap mt={4} spacing={2} position="relative">
        {pastilles.map((p) => (
          <WrapItem key={p}><Box bg="whiteAlpha.200" borderRadius="6px" px={2.5} py={1} fontSize="xs" fontWeight="500">{p}</Box></WrapItem>
        ))}
      </Wrap>
    </Box>
  );
}

function Indicateurs({ b }) {
  const d = b.demande;
  const auMoins = d && !d.exact ? "≥ " : "";
  return (
    <SimpleGrid columns={{ base: 1, sm: 2, xl: 5 }} spacing={4}>
      <Kpi accent libelle={`Projets de recrutement ${d?.annee ?? ""}`}
        valeur={d ? `${auMoins}${nombre(d.projets)}` : "n.d."}
        precision={d ? `${d.exact ? "" : "Au moins (valeurs masquées) · "}${d.rang_region}e famille sur ${d.nb_fap_region} · ${b.territoire}` : "Pas de famille FAP reliée"}
        source={d?.source} />
      <Kpi libelle="Part des projets difficiles" valeur={d ? pct(d.part_difficile) : "n.d."}
        precision={d ? `${nombre(d.difficiles)} projets jugés difficiles` : null} source={d?.source} />
      <Kpi libelle="Part des projets saisonniers" valeur={d ? pct(d.part_saisonnier) : "n.d."}
        precision={d ? `${nombre(d.saisonniers)} projets saisonniers` : null} source={d?.source} />
      <Kpi libelle="Salaire net médian mensuel" valeur={b.salaire ? euros(b.salaire.montant) : "n.d."}
        precision={b.salaire ? `Famille ${b.salaire.code_fap}${b.salaire.methode === "fap_parente" ? " (famille parente)" : ""} · national` : null}
        source={b.salaire?.source} />
      <Kpi libelle="Exposition à l'IA (rang)" valeur={b.ia ? `${nombre(b.ia.rang_pct)} / 100` : "n.d."}
        precision={b.ia ? (b.ia.methode === "fiche_parente" ? `Rang de la fiche ${b.ia.code_rome_origine}` : "Plus le rang est haut, plus le métier est exposé") : null}
        source={b.ia?.source} />
    </SimpleGrid>
  );
}

function Famille({ b, F }) {
  if (!b.fap) return null;
  return (
    <Panneau titre={`Famille professionnelle ${b.fap.code_fap} · ${b.fap.libelle}`} clic="Cliquer un métier pour l'analyser"
      sousTitre={`${b.fap.famille} · lien ${b.fap.statut === "confirme" ? "confirmé" : "confirmé indirectement"}, qualification « ${b.fap.qualification} »`}>
      <Text fontSize="sm">
        La demande et le salaire sont ceux de cette famille.
        {b.meme_fap.length > 0 && " Ces métiers en font aussi partie et affichent donc les mêmes chiffres :"}
      </Text>
      {b.meme_fap.length > 0 && (
        <Wrap mt={2}>{b.meme_fap.map((m) => (
          <WrapItem key={m.code_rome}>
            <Box as="button" type="button" onClick={() => F.regler({ metier: m.code_rome })} fontSize="xs" fontWeight="500"
              px={2.5} py={1} borderRadius="6px" borderWidth="1px" borderColor="bordure" bg="surface2"
              _hover={{ borderColor: "accent", color: "accent" }}>{m.libelle} ({m.code_rome})</Box>
          </WrapItem>))}
        </Wrap>
      )}
      <Source source={b.fap.source} mt={3} />
    </Panneau>
  );
}

function Territoire({ b, F }) {
  const d = b.demande;
  if (!d) return null;
  const deps = d.departements;
  const choisi = deps.find((x) => x.code_departement === F.dep);
  const sel = (i) => deps[i].code_departement === F.dep;
  const option = {
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: { top: 0, data: ["Projets", "dont difficiles"] },
    grid: { top: 32 },
    xAxis: { type: "value" },
    yAxis: { type: "category", inverse: true, data: deps.map((x) => x.libelle), axisLabel: libellesMarques(sel) },
    series: [
      { name: "Projets", type: "bar", data: deps.map((x) => x.projets), barGap: "-100%", barWidth: 12, itemStyle: { color: C.clair } },
      { name: "dont difficiles", type: "bar", data: marquer(deps.map((x) => x.difficiles), sel), barWidth: 12, itemStyle: { color: C.brand } },
    ],
  };
  const hauteur = Math.min(Math.max(260, deps.length * 26 + 50), 900);
  return (
    <Stack spacing={4}>
      {F.dep && (
        <Carte borderColor="selection" bg="selectionFond" py={3}>
          <Flex gap={6} wrap="wrap" align="center" fontSize="sm">
            <Text fontWeight="600" color="titre">{F.libelle("dep")}</Text>
            {choisi ? (<>
              <Text><b>{nombre(choisi.projets)}</b> projets</Text>
              <Text><b>{pct(choisi.part_difficile)}</b> jugés difficiles</Text>
              <Text><b>{nombre(choisi.saisonniers)}</b> saisonniers</Text>
              <Text color="discret">{pct(Math.round(1000 * choisi.projets / d.projets) / 10)} des projets de {b.territoire}</Text>
            </>) : <Text color="discret">Aucun projet BMO pour cette famille dans ce département.</Text>}
          </Flex>
        </Carte>
      )}
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1fr) minmax(0,1fr)" }} gap={4}>
        <Panneau titre="Projets par département" sousTitre={`${b.fap.libelle}, ${b.territoire}`} source={d.source} clic>
          <CarteFrance lignes={deps} champ="projets" libelleValeur="Projets" hauteur={400}
            codes={b.region ? deps.map((x) => x.code_departement) : undefined}
            selection={[F.dep]} onClic={(c) => F.basculer("dep", c)} />
        </Panneau>
        <Panneau titre="Projets et difficultés par département" clic
          sousTitre={`France entière : ${nombre(d.projets_france)} projets pour cette famille`} source={d.source}>
          <Box maxH="460px" overflowY="auto">
            <Graphique option={option} hauteur={hauteur}
              onClic={(p) => deps[p.dataIndex] && F.basculer("dep", deps[p.dataIndex].code_departement)} />
          </Box>
        </Panneau>
      </Grid>
    </Stack>
  );
}

function Formations({ f, territoire }) {
  return (
    <Panneau titre="Formations" sousTitre={`Mon Compte Formation · ${territoire}`} source={f.source}>
      <SimpleGrid columns={3} spacing={3} mb={4}>
        <Box><Text fontSize="xl" fontWeight="600" color="titre">{nombre(f.nombre)}</Text><Text fontSize="xs" color="discret">formations</Text></Box>
        <Box><Text fontSize="xl" fontWeight="600" color="titre">{euros(f.prix_median)}</Text><Text fontSize="xs" color="discret">prix médian</Text></Box>
        <Box><Text fontSize="xl" fontWeight="600" color="titre">{heures(f.heures_median)}</Text><Text fontSize="xs" color="discret">durée médiane</Text></Box>
      </SimpleGrid>
      {f.nombre === 0 && <Text fontSize="sm" color="discret">Aucune formation référencée pour ce métier sur ce territoire.</Text>}
      <Stack spacing={2}>
        {f.exemples.map((x, i) => (
          <Box key={i} borderTopWidth="1px" borderColor="bordure" pt={2}>
            <Text fontSize="sm" fontWeight="500" noOfLines={2}>{x.intitule}</Text>
            <Text fontSize="xs" color="discret" noOfLines={1}>
              {x.organisme || "Organisme non renseigné"} · {x.code_departement} · {heures(x.heures)} · {euros(x.prix_ttc)}{x.a_distance ? " · à distance possible" : ""}
            </Text>
          </Box>
        ))}
      </Stack>
      {f.sans_departement_france > 0 && (
        <Text fontSize="xs" color="discret" mt={3}>
          Et {nombre(f.sans_departement_france)} formations sans département (souvent à distance), France entière.
        </Text>
      )}
    </Panneau>
  );
}

function Passerelles({ p, F, search }) {
  return (
    <Panneau titre="Métiers proches" sousTitre="Passerelles du ROME et proximité de compétences" source={p.source} clic="Cliquer pour analyser">
      <Stack spacing={1}>
        {p.liste.map((x) => (
          <Box key={x.code_rome} as="button" type="button" textAlign="left" onClick={() => F.regler({ metier: x.code_rome })}
            px={2} py={1.5} mx={-2} borderRadius="6px" _hover={{ bg: "surface2" }}>
            <Flex justify="space-between" gap={2} fontSize="sm" mb={1}>
              <Text noOfLines={1}>{x.libelle}</Text>
              <Text fontWeight="600" flexShrink={0}>{x.proximite ?? "n.d."} / 100</Text>
            </Flex>
            <Jauge valeur={x.proximite} />
          </Box>
        ))}
        {!p.liste.length && <Text fontSize="sm" color="discret">Aucune passerelle dans le ROME.</Text>}
      </Stack>
      <Link as={RouterLink} to={{ pathname: "/mobilite", search }} fontSize="sm" fontWeight="600" color="accent" display="inline-flex" alignItems="center" gap={1} mt={4}>
        Explorer la mobilité <Icone nom="fleche" taille={14} /></Link>
    </Panneau>
  );
}

function Competences({ c, rome, search }) {
  return (
    <Panneau titre="Compétences principales" sousTitre={`${nombre(c.principales)} principales sur ${nombre(c.total)}`} source={c.source}>
      <Stack spacing={2}>
        {c.principales_liste.map((x) => (
          <Text key={x.code_ogr} fontSize="sm" borderTopWidth="1px" borderColor="bordure" pt={2} noOfLines={2}>{x.libelle}</Text>
        ))}
      </Stack>
      <Link as={RouterLink} to={{ pathname: `/metiers/${rome}`, search }} fontSize="sm" fontWeight="600" color="accent" display="inline-flex" alignItems="center" gap={1} mt={4}>
        Voir la fiche métier <Icone nom="fleche" taille={14} /></Link>
    </Panneau>
  );
}

export default function Barometre() {
  const F = useFiltres();
  const { search } = useLocation();
  usePortee({ region: true, dep: true, metier: true,
    fap: F.metier ? true : "le baromètre porte sur un métier ; la famille sert à proposer ses métiers" });
  const b = useApi(F.metier ? "/barometre" : null, { code_rome: F.metier, code_region: F.region });
  const d = b.donnees;
  const filtres = rechercheFiltres(search);

  return (
    <Box>
      <EnTete titre="Baromètre" description="L'état du marché pour un métier sur un territoire : demande, difficultés, salaire, exposition à l'IA et formations. Réglez le métier, la région et le département dans les filtres, ou cliquez la carte." />
      {!F.metier ? <Choisir F={F} /> : (
        <Etat charge={b.charge && !d} erreur={b.erreur}>
          {d && (
            <Stack spacing={4} opacity={b.charge ? 0.6 : 1} transition="opacity .2s">
              <Bandeau b={d} F={F} />
              <Indicateurs b={d} />
              <Territoire b={d} F={F} />
              <Famille b={d} F={F} />
              <Grid templateColumns={{ base: "minmax(0,1fr)", lg: "repeat(3, minmax(0,1fr))" }} gap={4}>
                <Formations f={d.formations} territoire={d.territoire} />
                <Passerelles p={d.passerelles} F={F} search={filtres} />
                <Competences c={d.competences} rome={F.metier} search={filtres} />
              </Grid>
              {!d.fap && <Badge alignSelf="flex-start" colorScheme="orange">Ce métier n'a pas de famille FAP : pas de demande ni de salaire.</Badge>}
              <Limites limites={[...d.limites,
                "BMO mesure des intentions d'embauche déclarées par les employeurs, pas des postes vacants.",
                "Le salaire est un net médian national (Dares 2023-2025) : il ne varie pas selon le territoire."]} />
            </Stack>
          )}
        </Etat>
      )}
    </Box>
  );
}
