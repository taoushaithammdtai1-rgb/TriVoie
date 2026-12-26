import { NavLink, Navigate, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import {
  Box, Button, Drawer, DrawerBody, DrawerCloseButton, DrawerContent, DrawerOverlay, Flex, IconButton, Link, Stack, Text,
  Tooltip, useDisclosure,
} from "@chakra-ui/react";
import Barometre from "./pages/Barometre.jsx";
import Marche from "./pages/Marche.jsx";
import Metiers from "./pages/Metiers.jsx";
import FicheMetier from "./pages/FicheMetier.jsx";
import Mobilite from "./pages/Mobilite.jsx";
import SalairesFormations from "./pages/SalairesFormations.jsx";
import Qualite from "./pages/Qualite.jsx";
import Accueil from "./pages/Accueil.jsx";
import EtapeCv from "./pages/voie/EtapeCv.jsx";
import EtapeCompetences from "./pages/voie/EtapeCompetences.jsx";
import Voies from "./pages/Voies.jsx";
import { ETAPES, etapesFaites } from "./composants/Etapes.jsx";
import Connexion from "./pages/compte/Connexion.jsx";
import Inscription from "./pages/compte/Inscription.jsx";
import MonCompte from "./pages/compte/MonCompte.jsx";
import Marque from "./composants/Marque.jsx";
import { Protege, useCompte } from "./compte.jsx";
import Icone from "./composants/Icones.jsx";
import BarreFiltres from "./composants/BarreFiltres.jsx";
import { rechercheFiltres } from "./filtres.jsx";

// Observatoire : les analyses du marché. Les filtres suivent d'une page à l'autre.
export const PAGES = [
  { chemin: "/barometre", titre: "Baromètre", icone: "barometre" },
  { chemin: "/marche", titre: "Marché du travail", icone: "marche" },
  { chemin: "/metiers", titre: "Métiers et compétences", icone: "metiers" },
  { chemin: "/mobilite", titre: "Mobilité", icone: "mobilite" },
  { chemin: "/salaires-formations", titre: "Salaires et formations", icone: "formation" },
  { chemin: "/qualite", titre: "Qualité des données", icone: "qualite" },
];

function Lien({ page, onClic, numero, faite }) {
  const { search } = useLocation();
  return (
    <NavLink to={{ pathname: page.chemin, search: numero ? "" : rechercheFiltres(search) }} style={{ textDecoration: "none" }} onClick={onClic}>
      {({ isActive }) => (
        <Flex align="center" gap={3} h="40px" pl={5} pr={3} borderRadius="6px" position="relative"
          bg={isActive ? "whiteAlpha.100" : "transparent"} color={isActive ? "white" : "whiteAlpha.700"}
          _hover={{ bg: "whiteAlpha.100", color: "white" }} transition="background .15s, color .15s">
          <Box position="absolute" left="6px" top={0} bottom={0} w="3px"
            bg={isActive ? "white" : "transparent"} borderRadius="full" />
          {numero ? (
            <Flex w="20px" h="20px" borderRadius="full" align="center" justify="center" fontSize="11px" fontWeight="800" flexShrink={0}
              bg={faite ? "green.500" : isActive ? "white" : "whiteAlpha.200"} color={faite ? "white" : isActive ? "marine.800" : "white"}>
              {faite ? "✓" : numero}</Flex>
          ) : <Icone nom={page.icone} taille={18} epaisseur={isActive ? 2.1 : 1.8} />}
          <Text fontSize="sm" fontWeight={isActive ? "600" : "500"}>{page.titre}</Text>
        </Flex>
      )}
    </NavLink>
  );
}

// Bas du menu : l'utilisateur connecté, ou les boutons de connexion et d'inscription.
function BlocCompte({ onClic }) {
  const { utilisateur, pret, deconnecter } = useCompte();
  const naviguer = useNavigate();
  if (!pret) return null;
  if (!utilisateur)
    return (
      <Stack spacing={2} mb={5}>
        <Button as={NavLink} to="/connexion" onClick={onClic} size="sm" bg="white" color="marine.800" _hover={{ bg: "ardoise.100" }}>
          Se connecter</Button>
        <Button as={NavLink} to="/inscription" onClick={onClic} size="sm" variant="outline" color="white" borderColor="whiteAlpha.400"
          _hover={{ bg: "whiteAlpha.100" }}>Créer un compte</Button>
      </Stack>
    );
  const nom = utilisateur.nom || utilisateur.email.split("@")[0];
  return (
    <Flex align="center" gap={2.5} mb={5} p={2} borderRadius="6px" bg="whiteAlpha.100">
      <Flex as={NavLink} to="/compte" onClick={onClic} align="center" gap={2.5} flex="1" minW={0} _hover={{ opacity: 0.85 }}>
        <Flex w="32px" h="32px" borderRadius="6px" bg="brand.500" align="center" justify="center" fontWeight="700" fontSize="sm" flexShrink={0}>
          {nom.charAt(0).toUpperCase()}</Flex>
        <Box minW={0}>
          <Text fontSize="sm" fontWeight="600" noOfLines={1}>{nom}</Text>
          <Text fontSize="xs" color="whiteAlpha.600" noOfLines={1}>Mon compte</Text>
        </Box>
      </Flex>
      <Tooltip label="Se déconnecter">
        <IconButton size="sm" variant="ghost" color="whiteAlpha.700" _hover={{ bg: "whiteAlpha.200", color: "white" }}
          aria-label="Se déconnecter" icon={<Icone nom="sortie" taille={16} />}
          onClick={async () => { await deconnecter(); onClic?.(); naviguer("/"); }} />
      </Tooltip>
    </Flex>
  );
}

// Ligne de voie en pointillés derrière les liens du menu, comme un marquage au sol.
const LIGNE = {
  "&::before": {
    content: '""', position: "absolute", left: "7px", top: "6px", bottom: "6px", w: "1px",
    backgroundImage: "linear-gradient(to bottom, rgba(255,255,255,.35) 50%, transparent 50%)", backgroundSize: "1px 10px",
  },
};

function Menu({ onClic }) {
  const { search } = useLocation();
  const { utilisateur } = useCompte();
  const faites = etapesFaites(utilisateur);
  return (
    <Flex direction="column" h="100%" bg="marine.800" _dark={{ bg: "marine.900" }} borderRightWidth="1px" borderColor="whiteAlpha.100" color="white" px={4} pt={6} pb={5}>
      <Flex as={NavLink} to="/" onClick={onClic} align="center" gap={3} px={1} mb={8} _hover={{ opacity: 0.9 }}>
        <Marque taille={38} />
        <Box>
          <Text fontSize="22px" fontWeight="800" lineHeight="1" letterSpacing="-0.02em">TriVoie</Text>
          <Text fontSize="xs" color="whiteAlpha.700" mt={1}>Choisir sa voie professionnelle</Text>
        </Box>
      </Flex>
      <Text fontSize="13px" fontWeight="600" color="whiteAlpha.600" px={1} mb={2}>Ma voie</Text>
      <Stack spacing={0.5} position="relative" sx={LIGNE}>
        {ETAPES.map((e) => <Lien key={e.n} page={e} numero={e.n} faite={faites[e.n]} onClic={onClic} />)}
      </Stack>
      <Text fontSize="13px" fontWeight="600" color="whiteAlpha.600" px={1} mt={7} mb={2}>Observatoire de l'emploi</Text>
      <Stack spacing={0.5} position="relative" sx={LIGNE}>{PAGES.map((p) => <Lien key={p.chemin} page={p} onClic={onClic} />)}</Stack>
      <Box flex="1" minH="24px" />
      <BlocCompte onClic={onClic} />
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

// Les filtres ne servent qu'à l'observatoire : ailleurs, une barre simple (menu sur mobile).
const OBSERVATOIRE = ["/barometre", "/marche", "/metiers", "/mobilite", "/salaires-formations", "/qualite"];

function Barre({ onMenu }) {
  const { pathname } = useLocation();
  if (OBSERVATOIRE.some((c) => pathname === c || pathname.startsWith(`${c}/`))) return <BarreFiltres onMenu={onMenu} />;
  return (
    <Flex display={{ base: "flex", xl: "none" }} as="header" position="sticky" top={0} zIndex={20} bg="surface"
      borderBottomWidth="1px" borderColor="bordure" px={4} py={2.5} align="center" gap={3}>
      <IconButton aria-label="Ouvrir le menu" variant="light" icon={<Icone nom="menu" />} onClick={onMenu} />
      <Flex as={NavLink} to="/" align="center" gap={2}><Marque taille={26} /><Text fontWeight="800" color="titre">TriVoie</Text></Flex>
    </Flex>
  );
}

export default function App() {
  const tiroir = useDisclosure();
  return (
    <Flex minH="100vh" bg="fond">
      <Box as="nav" aria-label="Navigation principale" display={{ base: "none", xl: "block" }} w="268px"
        flexShrink={0} position="sticky" top={0} h="100vh" overflowY="auto">
        <Menu />
      </Box>
      <Drawer isOpen={tiroir.isOpen} placement="left" onClose={tiroir.onClose}>
        <DrawerOverlay />
        <DrawerContent w="280px" maxW="280px">
          <DrawerCloseButton color="white" />
          <DrawerBody p={0}><Menu onClic={tiroir.onClose} /></DrawerBody>
        </DrawerContent>
      </Drawer>
      <Box flex="1" minW={0}>
        <Barre onMenu={tiroir.onOpen} />
        <Box as="main" px={{ base: 4, md: 6 }} pt={{ base: 4, md: 6 }} pb={10} maxW="1560px">
          <Routes>
            <Route path="/" element={<Accueil />} />
            <Route path="/ma-voie" element={<Navigate to="/ma-voie/cv" replace />} />
            <Route path="/ma-voie/cv" element={<Protege><EtapeCv /></Protege>} />
            <Route path="/ma-voie/competences" element={<Protege><EtapeCompetences /></Protege>} />
            <Route path="/ma-voie/voies" element={<Protege><Voies /></Protege>} />
            <Route path="/barometre" element={<Barometre />} />
            <Route path="/marche" element={<Marche />} />
            <Route path="/metiers" element={<Metiers />} />
            <Route path="/metiers/:code" element={<FicheMetier />} />
            <Route path="/mobilite" element={<Mobilite />} />
            <Route path="/salaires-formations" element={<SalairesFormations />} />
            <Route path="/qualite" element={<Qualite />} />
            <Route path="/connexion" element={<Connexion />} />
            <Route path="/inscription" element={<Inscription />} />
            <Route path="/compte" element={<Protege><MonCompte /></Protege>} />
            <Route path="/profil" element={<Navigate to="/ma-voie/competences" replace />} />
            <Route path="/voies" element={<Navigate to="/ma-voie/voies" replace />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Box>
      </Box>
    </Flex>
  );
}
