import { Link as RouterLink } from "react-router-dom";
import { Box, Button, Flex, Heading, SimpleGrid, Stack, Text } from "@chakra-ui/react";
import { Carte } from "../composants/base.jsx";
import Icone from "../composants/Icones.jsx";
import { ETAPES, etapeAFaire, etapesFaites } from "../composants/Etapes.jsx";
import { useCompte } from "../compte.jsx";
import { usePortee } from "../filtres.jsx";

const HORS = "l'accueil ne dépend pas des filtres";
const VOIES = [
  ["rester", "Rester et progresser", "Dans votre métier actuel."],
  ["evoluer", "Évoluer", "Vers un métier proche du vôtre."],
  ["reconvertir", "Se reconvertir", "Vers un autre domaine."],
];
const EXPLICATIONS = [
  "PDF, Word ou texte collé. Vos coordonnées sont masquées avant la lecture.",
  "Gardez ce qui vous correspond, retirez le reste, ajoutez ce qui manque.",
  "Les trois voies notées sur les mêmes critères, selon vos priorités.",
];

export default function Accueil() {
  usePortee({ region: HORS, dep: HORS, fap: HORS, metier: HORS });
  const { utilisateur } = useCompte();
  const faites = etapesFaites(utilisateur);
  const suite = etapeAFaire(utilisateur);
  const libelle = !utilisateur ? "Commencer" : faites[2] ? "Voir mes trois voies" : faites[1] ? "Continuer" : "Déposer mon CV";

  return (
    <Box maxW="1100px">
      <Box py={{ base: 6, md: 12 }}>
        <Text fontSize="sm" fontWeight="700" color="accent" mb={3}>
          {utilisateur?.nom ? `Bonjour ${utilisateur.nom}` : "Gratuit · données publiques françaises"}</Text>
        <Heading as="h1" fontSize={{ base: "34px", md: "52px" }} fontWeight="800" color="titre" letterSpacing="-0.03em" lineHeight="1.02" maxW="18ch">
          Rester, évoluer ou vous reconvertir ?</Heading>
        <Text fontSize={{ base: "md", md: "lg" }} color="discret" mt={4} maxW="56ch" lineHeight="1.55">
          Déposez votre CV : TriVoie compare vos trois voies avec les données de l'emploi en France
          (recrutements, salaires, formations, exposition à l'IA).</Text>
        <Flex gap={3} mt={7} wrap="wrap" align="center">
          <Button as={RouterLink} to={suite} variant="brand" size="lg" rightIcon={<Icone nom="fleche" taille={18} />}>{libelle}</Button>
          {!utilisateur && <Button as={RouterLink} to="/connexion?suivant=/ma-voie/cv" variant="ghost" size="lg">J'ai déjà un compte</Button>}
        </Flex>
        <Text fontSize="sm" color="discret" mt={3}>Environ 5 minutes. Vous pouvez supprimer votre CV à tout moment.</Text>
      </Box>

      <SimpleGrid columns={{ base: 1, md: 3 }} spacing={4}>
        {ETAPES.map((e, i) => (
          <Carte key={e.n}>
            <Flex align="center" gap={3} mb={2}>
              <Flex w="30px" h="30px" borderRadius="full" align="center" justify="center" fontWeight="800" fontSize="sm"
                bg={faites[e.n] ? "green.500" : "marine.800"} color="white" _dark={{ bg: faites[e.n] ? "green.500" : "brand.300", color: "marine.900" }}>{faites[e.n] ? "✓" : e.n}</Flex>
              <Text fontWeight="700" color="titre">{e.court}</Text>
            </Flex>
            <Text fontSize="sm" color="discret" lineHeight="1.5">{EXPLICATIONS[i]}</Text>
          </Carte>
        ))}
      </SimpleGrid>

      <SimpleGrid columns={{ base: 1, md: 3 }} spacing={4} mt={4}>
        {VOIES.map(([cle, titre, texte]) => (
          <Flex key={cle} gap={3} align="center" p={4} borderRadius="carte" borderLeftWidth="4px" borderColor={`voie.${cle}`} bg="surface">
            <Box><Text fontWeight="700" color="titre">{titre}</Text><Text fontSize="sm" color="discret">{texte}</Text></Box>
          </Flex>
        ))}
      </SimpleGrid>

      <Carte mt={8}>
        <Flex gap={4} align={{ base: "flex-start", md: "center" }} justify="space-between" direction={{ base: "column", md: "row" }}>
          <Stack spacing={1}>
            <Text fontWeight="700" color="titre">Vous voulez seulement explorer le marché de l'emploi ?</Text>
            <Text fontSize="sm" color="discret">L'observatoire montre les recrutements, les métiers, les salaires et les formations, sans compte.</Text>
          </Stack>
          <Button as={RouterLink} to="/barometre" variant="outline" leftIcon={<Icone nom="barometre" taille={16} />} flexShrink={0}>
            Ouvrir l'observatoire</Button>
        </Flex>
      </Carte>
    </Box>
  );
}
