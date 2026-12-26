import { forwardRef } from "react";
import {
  Box, Flex, Heading, ListItem, Skeleton, Stack, Text, Tooltip, UnorderedList,
} from "@chakra-ui/react";
import { date } from "../format.js";
import Icone from "./Icones.jsx";

// Carte TriVoie : blanche, filet fin, arrondi 6 px, sans ombre.
export const Carte = forwardRef(function Carte({ children, ...reste }, ref) {
  return (
    <Box ref={ref} bg="surface" borderRadius="carte" borderWidth="1px" borderColor="bordure" boxShadow="carte"
      p={{ base: 4, md: 5 }} minW={0} position="relative" {...reste}>
      {children}
    </Box>
  );
});

// Panneau directionnel : fond plein de la couleur de la voie, filet blanc intérieur.
// C'est le seul élément appuyé de la charte : logo, bandeau du baromètre, en-tête des voies.
export function Signal({ couleur = "brand.500", children, ...reste }) {
  return (
    <Box bg={couleur} color="white" borderRadius="panneau" p="5px" position="relative" overflow="hidden" {...reste}>
      <Box borderWidth="2px" borderColor="whiteAlpha.900" borderRadius="7px" px={{ base: 4, md: 6 }} py={{ base: 4, md: 5 }}
        position="relative" h="100%">
        {children}
      </Box>
    </Box>
  );
}

// Pastille carrée avec une icône (coin des cartes).
export function PastilleIcone({ nom, label, couleur = "accent", fond = "brand.50" }) {
  return (
    <Tooltip label={label} hasArrow isDisabled={!label}>
      <Flex w="30px" h="30px" borderRadius="6px" bg={fond} _dark={{ bg: "whiteAlpha.100" }} color={couleur}
        align="center" justify="center" flexShrink={0} aria-label={label} role={label ? "img" : undefined}>
        <Icone nom={nom} taille={17} />
      </Flex>
    </Tooltip>
  );
}

// Indication « ce graphique filtre la page » dans l'en-tête d'un panneau.
export function AideClic({ texte = "Cliquer pour filtrer" }) {
  return (
    <Flex align="center" gap={1.5} fontSize="xs" fontWeight="600" color="selection" bg="selectionFond"
      borderRadius="full" px={2.5} py={1} flexShrink={0} whiteSpace="nowrap">
      <Icone nom="clic" taille={14} />{texte}
    </Flex>
  );
}

export const Panneau = forwardRef(function Panneau({ titre, sousTitre, droite, source, icone, clic, children, ...reste }, ref) {
  return (
    <Carte ref={ref} scrollMarginTop="96px" {...reste}>
      {(titre || droite || clic) && (
        <Flex align="flex-start" justify="space-between" gap={3} mb={4} wrap="wrap">
          <Box minW={0} flex="1">
            {titre && <Heading as="h3" fontSize="17px" fontWeight="700" color="titre" lineHeight="1.3">{titre}</Heading>}
            {sousTitre && <Text fontSize="sm" color="discret" mt={0.5}>{sousTitre}</Text>}
          </Box>
          {clic && <AideClic texte={clic === true ? undefined : clic} />}
          {droite}
          {!droite && !clic && icone && <PastilleIcone nom={icone} />}
        </Flex>
      )}
      {children}
      {source && <Source source={source} mt={4} />}
    </Carte>
  );
});

// « D'où vient ce chiffre » : producteur, version ou date, territoire.
export function Source({ source, ...reste }) {
  if (!source) return null;
  const quand = source.version || (source.date ? date(source.date) : null);
  return (
    <Tooltip label={source.nom} hasArrow openDelay={300}>
      <Flex align="center" gap={1.5} fontSize="xs" color="discret" {...reste}>
        <Icone nom="info" taille={13} />
        <Text noOfLines={1}>
          Source : {source.producteur}{quand ? ` · ${quand}` : ""}{source.territoire ? ` · ${source.territoire}` : ""}
        </Text>
      </Flex>
    </Tooltip>
  );
}

// Indicateur clé : libellé, grand chiffre, précision, source.
// accent : filet bleu en haut (indicateur principal) ; selection : filet turquoise (chiffre filtré).
export function Kpi({ libelle, valeur, precision, source, accent, selection }) {
  const filet = selection ? "selection" : accent ? "accent" : "transparent";
  return (
    <Carte py={4} overflow="hidden" display="flex" flexDirection="column">
      <Box position="absolute" top={0} left={0} right={0} h="4px" bg={filet} />
      <Text fontSize="13px" color="discret" fontWeight="600" lineHeight="1.3" noOfLines={2}>{libelle}</Text>
      <Text fontSize={{ base: "28px", md: "32px" }} fontWeight="800" color="titre" lineHeight="1.1" letterSpacing="-0.02em" mt={2}>
        {valeur}</Text>
      {precision && <Text fontSize="xs" color="discret" mt={1.5} lineHeight="1.45">{precision}</Text>}
      <Box flex="1" />
      {source && <Source source={source} mt={3} pt={2.5} borderTopWidth="1px" borderColor="bordure" />}
    </Carte>
  );
}

// En-tête de page : titre, description, et à droite les réglages propres à la page.
export function EnTete({ titre, description, children }) {
  return (
    <Flex mb={6} justify="space-between" align={{ base: "stretch", lg: "flex-end" }} gap={4}
      direction={{ base: "column", lg: "row" }}>
      <Box minW={0}>
        <Heading as="h1" fontSize={{ base: "28px", md: "36px" }} fontWeight="800" color="titre"
          letterSpacing="-0.025em" lineHeight="1.05">{titre}</Heading>
        {description && <Text color="discret" mt={2} maxW="68ch" fontSize="md" lineHeight="1.5">{description}</Text>}
      </Box>
      {children && <Flex gap={3} wrap="wrap" align="flex-end">{children}</Flex>}
    </Flex>
  );
}

export function Limites({ limites, titre = "À savoir sur ces chiffres" }) {
  if (!limites?.length) return null;
  return (
    <Box borderRadius="carte" borderWidth="1px" borderColor="bordure" borderLeftWidth="3px" borderLeftColor="orange.400"
      bg="surface" p={{ base: 4, md: 5 }}>
      <Flex gap={3} align="flex-start">
        <PastilleIcone nom="info" couleur="orange.600" fond="orange.50" />
        <Box fontSize="sm">
          <Text fontWeight="600" color="titre" mb={1.5}>{titre}</Text>
          <UnorderedList spacing={1} color="discret" ms={4}>
            {limites.map((l) => <ListItem key={l}>{l}</ListItem>)}
          </UnorderedList>
        </Box>
      </Flex>
    </Box>
  );
}

// Chargement et erreur d'un appel à l'API.
export function Etat({ charge, erreur, children }) {
  if (erreur)
    return (
      <Carte>
        <Flex gap={3} align="center" color="red.500">
          <Icone nom="alerte" taille={22} />
          <Text fontWeight="500" color="texte">
            Les données n'ont pas pu être lues ({erreur}). Démarrez l'API et la base, puis rechargez la page.
          </Text>
        </Flex>
      </Carte>
    );
  if (charge)
    return (
      <Stack spacing={4}>
        <Flex gap={4}>{[0, 1, 2, 3].map((i) => <Skeleton key={i} flex="1" h="118px" borderRadius="6px" />)}</Flex>
        <Skeleton h="340px" borderRadius="6px" />
      </Stack>
    );
  return children;
}

// Barre de progression : fond clair, remplissage bleu.
export function Jauge({ valeur, couleur = "accent" }) {
  const v = Math.max(0, Math.min(100, valeur ?? 0));
  return (
    <Box h="6px" bg="surface2" borderRadius="full" overflow="hidden" minW="60px">
      <Box h="100%" w={`${v}%`} bg={couleur} borderRadius="full" />
    </Box>
  );
}

export const ESPACE = 4;
