import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import {
  Box, Drawer, DrawerBody, DrawerCloseButton, DrawerContent, DrawerOverlay, Flex, Link, Stack, Text, useDisclosure,
} from "@chakra-ui/react";
import Barometre from "./pages/Barometre.jsx";
import Marche from "./pages/Marche.jsx";
import Metiers from "./pages/Metiers.jsx";
import FicheMetier from "./pages/FicheMetier.jsx";
import Mobilite from "./pages/Mobilite.jsx";
import SalairesFormations from "./pages/SalairesFormations.jsx";
import Qualite from "./pages/Qualite.jsx";
import Icone from "./composants/Icones.jsx";
import BarreFiltres from "./composants/BarreFiltres.jsx";
import { rechercheFiltres } from "./filtres.jsx";

// Navigation : le baromètre d'abord, puis les analyses. Les filtres suivent d'une page à l'autre.
export const PAGES = [
  { chemin: "/barometre", titre: "Baromètre", icone: "barometre" },
  { chemin: "/marche", titre: "Marché du travail", icone: "marche" },
  { chemin: "/metiers", titre: "Métiers et compétences", icone: "metiers" },
  { chemin: "/mobilite", titre: "Mobilité", icone: "mobilite" },
  { chemin: "/salaires-formations", titre: "Salaires et formations", icone: "formation" },
  { chemin: "/qualite", titre: "Qualité des données", icone: "qualite" },
];

// Logo TriVoie : trois voies qui se rejoignent en une seule.
export function Marque({ taille = 34 }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 40 40" aria-hidden="true">
      <rect width="40" height="40" rx="9" fill="#1F7FBF" />
      <path d="M9 10c6 0 8 10 13 10M9 20h13M9 30c6 0 8-10 13-10" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
      <path d="M22 20h9M27 15.5l4.5 4.5-4.5 4.5" fill="none" stroke="#5CCACA" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function Lien({ page, onClic }) {
  const { search } = useLocation();
  return (
    <NavLink to={{ pathname: page.chemin, search: rechercheFiltres(search) }} style={{ textDecoration: "none" }} onClick={onClic}>
      {({ isActive }) => (
        <Flex align="center" gap={3} h="40px" px={3} borderRadius="8px" position="relative"
          bg={isActive ? "whiteAlpha.200" : "transparent"} color={isActive ? "white" : "whiteAlpha.700"}
          _hover={{ bg: "whiteAlpha.100", color: "white" }} transition="background .15s">
          {isActive && <Box position="absolute" left={0} top="9px" bottom="9px" w="3px" borderRadius="full" bg="turquoise.400" />}
          <Icone nom={page.icone} taille={18} epaisseur={isActive ? 2.1 : 1.8} />
          <Text fontSize="sm" fontWeight={isActive ? "600" : "500"}>{page.titre}</Text>
        </Flex>
      )}
    </NavLink>
  );
}

function Menu({ onClic }) {
  const { search } = useLocation();
  return (
    <Flex direction="column" h="100%" bg="marine.800" _dark={{ bg: "marine.900" }} color="white" px={4} pt={6} pb={5}>
      <Flex align="center" gap={3} px={1} mb={8}>
        <Marque />
        <Box>
          <Text fontSize="lg" fontWeight="700" lineHeight="1" letterSpacing="0.01em">TriVoie</Text>
          <Text fontSize="xs" color="whiteAlpha.600" mt={1}>Observatoire emploi · métiers</Text>
        </Box>
      </Flex>
      <Text fontSize="11px" fontWeight="600" color="whiteAlpha.500" textTransform="uppercase" letterSpacing="0.08em" px={3} mb={2}>
        Tableau de bord</Text>
      <Stack spacing={0.5}>{PAGES.map((p) => <Lien key={p.chemin} page={p} onClic={onClic} />)}</Stack>
      <Box flex="1" minH="24px" />
      <Box borderTopWidth="1px" borderColor="whiteAlpha.200" pt={4} px={1}>
        <Text fontSize="xs" fontWeight="600" color="whiteAlpha.800">Données publiques</Text>
        <Text fontSize="xs" color="whiteAlpha.600" mt={1} lineHeight="1.5">
          France Travail (BMO, ROME), Dares, HEC Paris (LIFT), Caisse des Dépôts, IGN.</Text>
        <Link as={NavLink} to={{ pathname: "/qualite", search: rechercheFiltres(search) }} onClick={onClic}
          fontSize="xs" fontWeight="600" color="turquoise.300" display="inline-flex" alignItems="center" gap={1} mt={2}>
          Sources et qualité <Icone nom="fleche" taille={13} /></Link>
      </Box>
    </Flex>
  );
}

export default function App() {
  const tiroir = useDisclosure();
  return (
    <Flex minH="100vh" bg="fond">
      <Box as="nav" aria-label="Navigation principale" display={{ base: "none", xl: "block" }} w="248px"
        flexShrink={0} position="sticky" top={0} h="100vh" overflowY="auto">
        <Menu />
      </Box>
      <Drawer isOpen={tiroir.isOpen} placement="left" onClose={tiroir.onClose}>
        <DrawerOverlay />
        <DrawerContent w="260px" maxW="260px">
          <DrawerCloseButton color="white" />
          <DrawerBody p={0}><Menu onClic={tiroir.onClose} /></DrawerBody>
        </DrawerContent>
      </Drawer>
      <Box flex="1" minW={0}>
        <BarreFiltres onMenu={tiroir.onOpen} />
        <Box as="main" px={{ base: 4, md: 6 }} pt={{ base: 4, md: 6 }} pb={10} maxW="1560px">
          <Routes>
            <Route path="/" element={<Navigate to="/barometre" replace />} />
            <Route path="/barometre" element={<Barometre />} />
            <Route path="/marche" element={<Marche />} />
            <Route path="/metiers" element={<Metiers />} />
            <Route path="/metiers/:code" element={<FicheMetier />} />
            <Route path="/mobilite" element={<Mobilite />} />
            <Route path="/salaires-formations" element={<SalairesFormations />} />
            <Route path="/qualite" element={<Qualite />} />
            <Route path="*" element={<Navigate to="/barometre" replace />} />
          </Routes>
        </Box>
      </Box>
    </Flex>
  );
}
