import { useState } from "react";
import {
  Alert, AlertIcon, Box, Flex, FormControl, FormErrorMessage, FormHelperText, FormLabel, IconButton, Input,
  InputGroup, InputRightElement, Text,
} from "@chakra-ui/react";
import Icone from "../../composants/Icones.jsx";
import Marque from "../../composants/Marque.jsx";

// Cadre commun des pages de compte : logo, titre, carte centrée.
export function CadreCompte({ titre, sousTitre, children, pied }) {
  return (
    <Flex justify="center" py={{ base: 4, md: 10 }}>
      <Box w="100%" maxW="440px">
        <Flex direction="column" align="center" textAlign="center" mb={6}>
          <Marque taille={44} />
          <Text as="h1" fontSize="32px" fontWeight="800" letterSpacing="-0.025em" lineHeight="1.1" color="titre" mt={4}>{titre}</Text>
          {sousTitre && <Text fontSize="sm" color="discret" mt={1.5}>{sousTitre}</Text>}
        </Flex>
        <Box bg="surface" borderWidth="1px" borderColor="bordure" borderRadius="carte" boxShadow="carte" p={{ base: 5, md: 7 }}>
          {children}
        </Box>
        {pied && <Box mt={5} textAlign="center" fontSize="sm" color="discret">{pied}</Box>}
      </Box>
    </Flex>
  );
}

export function Erreur({ message }) {
  if (!message) return null;
  return <Alert status="error" fontSize="sm" mb={4}><AlertIcon />{message}</Alert>;
}

// Champ mot de passe avec bouton afficher / masquer.
export function ChampMotDePasse({ id, label, valeur, onChange, aide, erreur, autoComplete = "current-password" }) {
  const [visible, setVisible] = useState(false);
  return (
    <FormControl isInvalid={!!erreur} isRequired>
      <FormLabel htmlFor={id}>{label}</FormLabel>
      <InputGroup>
        <Input id={id} type={visible ? "text" : "password"} value={valeur} onChange={(e) => onChange(e.target.value)}
          autoComplete={autoComplete} maxLength={128} h="42px" fontSize="16px" pr="44px" />
        <InputRightElement h="42px">
          <IconButton size="sm" variant="ghost" color="discret" onClick={() => setVisible(!visible)}
            aria-label={visible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
            icon={<Icone nom={visible ? "oeilBarre" : "oeil"} taille={17} />} />
        </InputRightElement>
      </InputGroup>
      {erreur ? <FormErrorMessage>{erreur}</FormErrorMessage> : aide && <FormHelperText fontSize="xs">{aide}</FormHelperText>}
    </FormControl>
  );
}

// Indication de longueur du mot de passe (règle : 12 caractères minimum).
export function Longueur({ mdp }) {
  const n = mdp.length;
  const niveau = n === 0 ? 0 : n < 12 ? 1 : n < 16 ? 2 : 3;
  const couleurs = ["bordure", "red.500", "orange.500", "green.500"];
  const textes = ["Au moins 12 caractères", `${n} / 12 caractères`, "Correct", "Robuste"];
  return (
    <Flex align="center" gap={2} mt={2}>
      {[1, 2, 3].map((i) => <Box key={i} flex="1" h="4px" borderRadius="full" bg={niveau >= i ? couleurs[niveau] : "bordure"} />)}
      <Text fontSize="xs" color="discret" minW="120px" textAlign="right">{textes[niveau]}</Text>
    </Flex>
  );
}
