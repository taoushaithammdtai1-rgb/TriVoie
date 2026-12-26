import { NavLink } from "react-router-dom";
import { Box, Flex, Text } from "@chakra-ui/react";
import { useCompte } from "../compte.jsx";
import Icone from "./Icones.jsx";

// Les trois étapes du parcours « Ma voie ».
export const ETAPES = [
  { n: 1, chemin: "/ma-voie/cv", titre: "Mon CV", court: "Déposer mon CV" },
  { n: 2, chemin: "/ma-voie/competences", titre: "Mes compétences", court: "Vérifier mes compétences" },
  { n: 3, chemin: "/ma-voie/voies", titre: "Mes trois voies", court: "Comparer mes voies" },
];

// Étapes faites, lues dans le compte (`cv` : null ou { valide }).
export function etapesFaites(utilisateur) {
  const cv = utilisateur?.cv;
  return { 1: !!cv, 2: !!cv?.valide, 3: false };
}

// Où reprendre le parcours.
export function etapeAFaire(utilisateur) {
  if (!utilisateur) return "/inscription?suivant=/ma-voie/cv";
  const f = etapesFaites(utilisateur);
  if (!f[1]) return "/ma-voie/cv";
  if (!f[2]) return "/ma-voie/competences";
  return "/ma-voie/voies";
}

function Pastille({ n, faite, active }) {
  return (
    <Flex w="28px" h="28px" borderRadius="full" align="center" justify="center" flexShrink={0} fontSize="sm" fontWeight="800"
      bg={active ? "marine.800" : faite ? "green.500" : "surface2"} color={active || faite ? "white" : "discret"}
      _dark={{ bg: active ? "brand.300" : faite ? "green.500" : "whiteAlpha.200", color: active ? "marine.900" : "white" }}>
      {faite && !active ? "✓" : n}
    </Flex>
  );
}

// Barre d'étapes en haut des pages du parcours.
export default function Etapes({ actuelle }) {
  const { utilisateur } = useCompte();
  const faites = etapesFaites(utilisateur);
  return (
    <Flex as="nav" aria-label="Étapes" gap={{ base: 2, md: 3 }} mb={6} align="center" wrap="wrap">
      {ETAPES.map((e, i) => {
        const accessible = e.n === 1 || faites[e.n - 1] || faites[e.n];
        const contenu = (
          <Flex align="center" gap={2.5} opacity={accessible ? 1 : 0.55}>
            <Pastille n={e.n} faite={faites[e.n]} active={e.n === actuelle} />
            <Text fontSize="sm" fontWeight={e.n === actuelle ? "700" : "500"} color={e.n === actuelle ? "titre" : "discret"}
              display={{ base: e.n === actuelle ? "block" : "none", md: "block" }}>{e.titre}</Text>
          </Flex>
        );
        return (
          <Flex key={e.n} align="center" gap={{ base: 2, md: 3 }}>
            {accessible
              ? <NavLink to={e.chemin} aria-current={e.n === actuelle ? "step" : undefined}>{contenu}</NavLink>
              : <Box aria-disabled="true">{contenu}</Box>}
            {i < ETAPES.length - 1 && <Box w={{ base: "16px", md: "40px" }} h="2px" bg="bordure" borderRadius="full" />}
          </Flex>
        );
      })}
    </Flex>
  );
}
