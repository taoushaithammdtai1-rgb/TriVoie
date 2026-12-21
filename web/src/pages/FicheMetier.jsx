import { useState } from "react";
import { Link as RouterLink, useLocation, useParams } from "react-router-dom";
import {
  Badge, Box, Button, Flex, Grid, Heading, Link, SimpleGrid, Stack, Tag, Text, Wrap, WrapItem,
} from "@chakra-ui/react";
import { useApi } from "../api.js";
import { Etat, Kpi, Panneau, Source } from "../composants/base.jsx";
import Tableau from "../composants/Tableau.jsx";
import { nombre } from "../format.js";
import { rechercheAvecMetier, rechercheFiltres, useFiltres, usePortee } from "../filtres.jsx";

const STATUTS = { confirme: "confirmé", confirme_indirect: "confirmé indirectement", a_valider: "à valider", infirme: "infirmé" };

function MotsCles({ mots }) {
  const [tout, setTout] = useState(false);
  const types = [...new Set(mots.map((m) => m.type))];
  return (
    <Stack spacing={4}>
      {types.map((t) => {
        const liste = mots.filter((m) => m.type === t);
        const visibles = tout ? liste : liste.slice(0, 14);
        return (
          <Box key={t}>
            <Text fontSize="xs" color="discret" mb={2}>{t} · {nombre(liste.length)}</Text>
            <Wrap spacing={2}>{visibles.map((m) => (
              <WrapItem key={m.mot_cle}>
                <Tag size="sm" variant={m.coeur_de_metier ? "solid" : "subtle"} colorScheme={m.coeur_de_metier ? "brand" : "gray"}>{m.mot_cle}</Tag>
              </WrapItem>))}
            </Wrap>
          </Box>
        );
      })}
      {mots.length > 0 && <Button size="sm" variant="link" alignSelf="flex-start" onClick={() => setTout(!tout)}>
        {tout ? "Afficher moins" : "Afficher tous les mots-clés"}</Button>}
      {!mots.length && <Text fontSize="sm" color="discret">Aucun mot-clé de CV pour ce métier.</Text>}
    </Stack>
  );
}

export default function FicheMetier() {
  const { code } = useParams();
  const F = useFiltres();
  const { search } = useLocation();
  const filtres = rechercheFiltres(search);
  const avecCe = rechercheAvecMetier(search, code, F.index);
  usePortee({ metier: "la fiche affiche le métier de l'adresse", fap: "la fiche affiche le métier de l'adresse",
    region: "le référentiel ROME est national", dep: "le référentiel ROME est national" });
  const f = useApi(`/metiers/${encodeURIComponent(code)}`);
  const m = f.donnees;
  return (
    <Box>
      <Link as={RouterLink} to={{ pathname: "/metiers", search: filtres }} fontSize="sm" fontWeight="600" color="accent">← Catalogue des métiers</Link>
      <Etat charge={f.charge} erreur={f.erreur}>
        {m && (
          <Stack spacing={4} mt={3}>
            <Flex justify="space-between" gap={4} wrap="wrap" align="flex-end">
              <Box minW={0}>
                <Heading as="h1" fontSize={{ base: "22px", md: "26px" }} fontWeight="600" color="titre">{m.libelle}</Heading>
                <Flex gap={2} mt={2} wrap="wrap" align="center">
                  <Badge textTransform="none" px={2}>{m.code_rome}</Badge>
                  <Text fontSize="sm" color="discret">{m.grand_domaine} › {m.code_domaine} · {m.libelle_domaine}</Text>
                  {m.pilote && <Badge colorScheme="brand" textTransform="none">métier pilote</Badge>}
                </Flex>
              </Box>
              <Flex gap={2} wrap="wrap">
                {F.metier !== m.code_rome && <Button size="sm" variant="light" onClick={() => F.regler({ metier: m.code_rome })}>Sélectionner comme filtre</Button>}
                <Button size="sm" variant="brand" as={RouterLink} to={{ pathname: "/barometre", search: avecCe }}>Baromètre</Button>
                <Button size="sm" variant="lightBrand" as={RouterLink} to={{ pathname: "/mobilite", search: avecCe }}>Mobilité</Button>
              </Flex>
            </Flex>

            <SimpleGrid columns={{ base: 1, sm: 2, xl: 4 }} spacing={4}>
              <Kpi libelle="Statut" valeur={m.emploi_cadre === null ? "n.d." : m.emploi_cadre ? "Cadre" : "Non cadre"} source={m.sources.rome} />
              <Kpi libelle="Exposition à l'IA (rang)" valeur={m.rang_ia_pct === null ? "n.d." : `${nombre(Math.round(m.rang_ia_pct * 10) / 10)} / 100`}
                precision={m.ia_methode === "fiche_parente" ? `Rang de la fiche ${m.ia_code_rome_origine}` : null} source={m.sources.lift} />
              <Kpi libelle="Passerelles du ROME" valeur={`${nombre(m.passerelles.sortantes)} sortantes`}
                precision={`${nombre(m.passerelles.entrantes)} métiers mènent à celui-ci`} source={m.sources.rome} />
              <Kpi libelle="Formations référencées" valeur={nombre(m.formations)}
                precision={m.formations ? "Mon Compte Formation" : "Hors de l'extrait des métiers pilotes"} source={m.sources.formations} />
            </SimpleGrid>

            <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "minmax(0,1fr) minmax(0,1fr)" }} gap={4}>
              <Panneau titre="Classification" source={m.sources.metier_fap}>
                <Stack spacing={3} fontSize="sm">
                  <Text><Text as="span" color="discret">Fiche parente : </Text>
                    {m.code_rome_parent ? <Link as={RouterLink} to={`/metiers/${m.code_rome_parent}`} color="accent">{m.libelle_parent} ({m.code_rome_parent})</Link> : "aucune (fiche principale)"}</Text>
                  {m.enfants.length > 0 && <Text><Text as="span" color="discret">Fiches rattachées : </Text>
                    {m.enfants.map((e, i) => <span key={e.code_rome}>{i ? ", " : ""}<Link as={RouterLink} to={`/metiers/${e.code_rome}`} color="accent">{e.libelle}</Link></span>)}</Text>}
                  <Text color="discret">Familles professionnelles (FAP-2021)</Text>
                  {m.fap.length ? (
                    <Tableau recherche={false} parPage={10} lignes={m.fap} colonnes={[
                      { cle: "code_fap", titre: "FAP" }, { cle: "libelle", titre: "Libellé" },
                      { cle: "qualification", titre: "Qualification" },
                      { cle: "statut", titre: "Statut", rendu: (x) => `${STATUTS[x.statut] || x.statut}${x.par_defaut ? " · par défaut" : ""}` },
                    ]} />
                  ) : <Text>Aucun lien FAP : seuls les 8 métiers pilotes sont reliés.</Text>}
                </Stack>
              </Panneau>
              <Panneau titre="Mots-clés de CV" sousTitre="En bleu : cœur de métier" source={m.sources.mots_cles}>
                <MotsCles mots={m.mots_cles} />
              </Panneau>
            </Grid>

            <Panneau titre={`Compétences (${nombre(m.competences.length)})`} sousTitre="Compétences et macro-compétences du ROME ; « principale » = cœur de métier">
              <Tableau lignes={m.competences} parPage={12} placeholder="Rechercher une compétence…" colonnes={[
                { cle: "libelle", titre: "Compétence" },
                { cle: "type", titre: "Type", rendu: (x) => (x.type === "macro" ? "Macro-compétence" : "Compétence") },
                { cle: "principale", titre: "Principale", tri: (x) => +x.principale, rendu: (x) => (x.principale ? <Badge colorScheme="brand">oui</Badge> : "—") },
                { cle: "macro", titre: "Macro-compétence", rendu: (x) => x.macro || "—" },
                { cle: "objectif", titre: "Objectif" },
              ]} />
              <Source source={m.sources.rome} mt={3} />
            </Panneau>
          </Stack>
        )}
      </Etat>
    </Box>
  );
}
