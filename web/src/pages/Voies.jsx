import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import {
  Accordion, AccordionButton, AccordionIcon, AccordionItem, AccordionPanel, Box, Button, Collapse, Flex, Select, SimpleGrid, Slider, SliderFilledTrack, SliderMark, SliderThumb,
  SliderTrack, Stack, Text, Tooltip, useDisclosure,
} from "@chakra-ui/react";
import { Carte, EnTete, Etat, Jauge, Limites, Panneau, Signal, Source } from "../composants/base.jsx";
import { useApi } from "../api.js";
import Etapes from "../composants/Etapes.jsx";
import { usePortee } from "../filtres.jsx";
import { euros, heures, nombre } from "../format.js";

const HORS = "les voies dépendent de votre profil";
const CRITERES = ["competences", "formation", "demande", "salaire", "ia", "faisabilite"];
const TITRES = {
  rester: ["Rester et progresser", "Votre métier actuel"],
  evoluer: ["Évoluer vers un métier proche", "Passerelle ROME ou transition réaliste"],
  reconvertir: ["Se reconvertir", "Un autre domaine"],
};
const AIDE = {
  competences: "Proximité entre vos compétences validées et celles du métier : arborescence du ROME et sens des compétences (modèle d'embeddings).",
  formation: "Plus la durée médiane des formations est courte, plus la note est haute (plafond 1 200 h).",
  demande: "Rang des projets de recrutement de la famille de métiers (BMO), dans votre département si indiqué.",
  salaire: "Rang du salaire net médian de la famille de métiers parmi toutes les familles (Dares).",
  ia: "100 moins le rang d'exposition théorique à l'IA (indice LIFT).",
  faisabilite: "Probabilité, estimée par un modèle de machine learning appris sur les 18 601 passerelles du ROME, que ce changement de métier soit une transition réaliste. Rester vaut 100.",
};

function Priorites({ valeurs, libelles, onChange }) {
  const [local, setLocal] = useState(valeurs);
  return (
    <Box>
      <Text fontSize="xs" color="discret" mb={4}>De 0 (ignoré) à 5 (très important).</Text>
      <SimpleGrid columns={{ base: 1, sm: 2, lg: 3, "2xl": 6 }} spacing={6}>
        {CRITERES.map((k) => (
          <Box key={k} pb={4}>
            <Flex justify="space-between" fontSize="sm" mb={2}>
              <Tooltip label={AIDE[k]} hasArrow><Text fontWeight="600" color="titre">{libelles[k]}</Text></Tooltip>
              <Text fontWeight="800" color="titre">{local[k]}</Text>
            </Flex>
            <Slider min={0} max={5} step={1} value={local[k]} aria-label={libelles[k]}
              onChange={(v) => setLocal((l) => ({ ...l, [k]: v }))} onChangeEnd={(v) => onChange({ ...local, [k]: v })}>
              {[0, 5].map((m) => <SliderMark key={m} value={m} mt={2} ml={-1} fontSize="xs" color="discret">{m}</SliderMark>)}
              <SliderTrack h="6px" borderRadius="full"><SliderFilledTrack bg="marine.700" _dark={{ bg: "brand.300" }} /></SliderTrack>
              <SliderThumb boxSize={5} borderWidth="3px" borderColor="marine.700" />
            </Slider>
          </Box>
        ))}
      </SimpleGrid>
    </Box>
  );
}

function detailCritere(k, d) {
  if (!d) return null;
  if (k === "competences") return `${d.acquises} acquises · ${d.proches} proches · ${d.a_developper} à développer`;
  if (k === "formation") return `Durée médiane ${heures(d.heures_median)} · prix médian ${euros(d.prix_median)} · ${nombre(d.nombre)} formations (${d.territoire})`;
  if (k === "demande") return `${d.exact === false ? "au moins " : ""}${nombre(d.projets)} projets · ${d.territoire}`;
  if (k === "salaire") return `${euros(d.montant)} net par mois (médiane ${d.periode})`;
  if (k === "ia") return `Rang d'exposition ${d.rang_pct} / 100`;
  if (k === "faisabilite") return d.texte || `Probabilité estimée par le modèle : ${Math.round(100 * d.probabilite)} %`;
  return null;
}

// Points forts et point faible d'une voie : critères comptés où elle est la meilleure ou la moins bonne des trois.
function resume(v, donnees) {
  // Pour « rester », la transition vaut toujours 100 : ce n'est pas un point fort utile.
  const retenus = donnees.criteres_retenus.filter((k) => v.notes[k] != null && !(k === "faisabilite" && v.voie === "rester"));
  const notes = (k) => donnees.voies.map((x) => x.notes[k]).filter((n) => n != null);
  const forts = retenus.filter((k) => v.notes[k] >= Math.max(...notes(k)) && v.notes[k] >= 50)
    .sort((a, b) => v.notes[b] - v.notes[a]).slice(0, 2);
  const faibles = retenus.filter((k) => v.notes[k] < 35).sort((a, b) => v.notes[a] - v.notes[b]).slice(0, 1);
  return { forts, faibles };
}

function Detail({ v, donnees, couleur }) {
  const ecarts = v.details.competences.ecarts;
  return (
    <Stack spacing={3} pt={2}>
      {CRITERES.map((k) => {
        const retenu = donnees.criteres_retenus.includes(k);
        const n = v.notes[k];
        return (
          <Box key={k} opacity={retenu ? 1 : 0.5}>
            <Flex justify="space-between" fontSize="sm" mb={1}>
              <Tooltip label={AIDE[k]} hasArrow><Text fontWeight="500">{donnees.libelles[k]}{!retenu && <Text as="span" color="discret"> (non compté)</Text>}</Text></Tooltip>
              <Text fontWeight="800">{n ?? "n.d."}</Text>
            </Flex>
            <Jauge valeur={n} couleur={retenu ? couleur : "gray.400"} />
            <Text fontSize="xs" color="discret" mt={1}>{n == null ? `Donnée absente : ${v.manques[k]}` : detailCritere(k, v.details[k])}</Text>
          </Box>
        );
      })}
      {ecarts.a_developper.length > 0 && (
        <Box pt={2}>
          <Text fontSize="13px" fontWeight="700" color="titre" mb={1.5}>Compétences à développer</Text>
          <Stack spacing={1}>{ecarts.a_developper.map((c) => <Text key={c.code_ogr} fontSize="sm">· {c.libelle}</Text>)}</Stack>
        </Box>
      )}
      {ecarts.acquises.length > 0 && (
        <Box>
          <Text fontSize="13px" fontWeight="700" color="titre" mb={1.5}>Déjà acquises</Text>
          <Stack spacing={1}>{ecarts.acquises.map((c) => <Text key={c.code_ogr} fontSize="sm">· {c.libelle}</Text>)}</Stack>
        </Box>
      )}
      {v.details.formation?.exemples?.length > 0 && (
        <Box>
          <Text fontSize="13px" fontWeight="700" color="titre" mb={1.5}>Exemples de formations</Text>
          <Stack spacing={1.5}>
            {v.details.formation.exemples.map((f, i) => (
              <Text key={i} fontSize="sm">{f.intitule} <Text as="span" color="discret">· {heures(f.heures)} · {euros(f.prix_ttc)}{f.a_distance ? " · à distance" : ""}</Text></Text>
            ))}
          </Stack>
        </Box>
      )}
      <Stack spacing={1} pt={3} borderTopWidth="1px" borderColor="bordure">
        {["competences", "demande", "salaire", "ia", "faisabilite"].map((k) => <Source key={k} source={v.sources[k]} />)}
      </Stack>
    </Stack>
  );
}

function Voie({ v, donnees, onChoisir }) {
  const [titre, sous] = TITRES[v.voie];
  const choix = v.voie === "rester" ? null : donnees.candidats[v.voie];
  const couleur = `voie.${v.voie}`;
  const detail = useDisclosure();
  const changer = useDisclosure();
  const { forts, faibles } = resume(v, donnees);
  const premier = v.rang === 1;
  return (
    <Carte as="section" aria-label={`${titre}, ${v.rang}${premier ? "re" : "e"}`} borderTopWidth="5px" borderTopColor={couleur}
      boxShadow={premier ? "0 0 0 2px var(--chakra-colors-accent)" : undefined}>
      <Flex justify="space-between" align="flex-start" gap={3}>
        <Box minW={0}>
          <Text fontSize="13px" fontWeight="600" color="discret">{premier ? "Recommandé · " : ""}{v.rang}{premier ? "re" : "e"} place</Text>
          <Text as="h2" fontSize="20px" fontWeight="800" color="titre" lineHeight="1.15" mt={1}>{titre}</Text>
        </Box>
        <Flex align="baseline" gap={1} flexShrink={0}>
          <Text fontSize="40px" fontWeight="800" lineHeight="1" color={couleur} letterSpacing="-0.03em">{v.note ?? "n.d."}</Text>
          <Text fontSize="sm" color="discret">/100</Text>
        </Flex>
      </Flex>
      <Text fontSize="md" fontWeight="700" color="titre" mt={3}>{v.libelle}</Text>
      <Text fontSize="xs" color="discret">{sous}</Text>

      <Stack spacing={1.5} mt={4}>
        {forts.map((k) => <Flex key={k} gap={2} fontSize="sm"><Text color="green.500" fontWeight="800">+</Text><Text>{donnees.libelles[k]} ({v.notes[k]})</Text></Flex>)}
        {faibles.map((k) => <Flex key={k} gap={2} fontSize="sm"><Text color="red.500" fontWeight="800">−</Text><Text>{donnees.libelles[k]} ({v.notes[k]})</Text></Flex>)}
        {!forts.length && !faibles.length && <Text fontSize="sm" color="discret">Notes moyennes sur tous les critères.</Text>}
      </Stack>

      <Flex gap={2} mt={4} wrap="wrap">
        <Button size="sm" variant="outline" onClick={detail.onToggle}>{detail.isOpen ? "Masquer le détail" : "Voir le détail"}</Button>
        {choix && <Button size="sm" variant="ghost" onClick={changer.onToggle}>Autre métier</Button>}
      </Flex>
      {choix && (
        <Collapse in={changer.isOpen} animateOpacity>
          <Select size="sm" mt={3} aria-label={`Métier de la voie ${titre.toLowerCase()}`} value={v.code_rome} onChange={(e) => onChoisir(v.voie, e.target.value)}>
            {!choix.some((c) => c.code_rome === v.code_rome) && <option value={v.code_rome}>{v.libelle}</option>}
            {choix.map((c) => (
              <option key={c.code_rome} value={c.code_rome}>
                {c.libelle}{c.faisabilite != null ? ` · réaliste à ${c.faisabilite} %` : ""}{c.complet ? "" : " · données partielles"}</option>
            ))}
          </Select>
        </Collapse>
      )}
      <Collapse in={detail.isOpen} animateOpacity><Box mt={4}><Detail v={v} donnees={donnees} couleur={couleur} /></Box></Collapse>
    </Carte>
  );
}

function Recommandation({ donnees }) {
  const v = donnees.voies.find((x) => x.rang === 1);
  if (!v) return null;
  const [titre] = TITRES[v.voie];
  const { forts } = resume(v, donnees);
  const proches = donnees.voies_tres_proches.length > 0;
  return (
    <Signal couleur={`voie.${v.voie}`}>
      <Text fontSize="13px" fontWeight="600" color="whiteAlpha.900">Selon vos priorités</Text>
      <Text as="h2" fontSize={{ base: "24px", md: "30px" }} fontWeight="800" lineHeight="1.1" letterSpacing="-0.02em" mt={1}>
        {titre} : {v.libelle}</Text>
      <Text fontSize="md" color="whiteAlpha.900" mt={2} maxW="70ch">
        {forts.length ? `Cette voie est la mieux placée pour : ${forts.map((k) => donnees.libelles[k].toLowerCase()).join(" et ")}. ` : ""}
        {proches ? "Attention : certaines voies sont très proches (moins de 5 points d'écart), regardez aussi les autres." : ""}
      </Text>
    </Signal>
  );
}

// Étape 3 : les trois voies, notées sur les mêmes critères selon les priorités.
export default function Voies() {
  usePortee({ region: HORS, dep: HORS, fap: HORS, metier: HORS });
  const [params, setParams] = useState({});
  const { donnees, erreur, charge } = useApi("/voies", params);
  const doitValider = erreur && /profil|CV/i.test(erreur);

  return (
    <Box>
      <Etapes actuelle={3} />
      <EnTete titre="Vos trois voies"
        description="Chaque voie est notée de 0 à 100 sur les mêmes critères. Ouvrez le détail pour comprendre une note.">
        <Button as={RouterLink} to="/ma-voie/competences" size="sm" variant="ghost">Modifier mes compétences</Button>
      </EnTete>
      {doitValider ? (
        <Carte maxW="640px">
          <Text fontWeight="600" color="titre">{erreur}</Text>
          <Text fontSize="sm" color="discret" mt={1}>Le calcul commence une fois vos compétences vérifiées.</Text>
          <Button as={RouterLink} to="/ma-voie/competences" variant="brand" mt={4}>Vérifier mes compétences</Button>
        </Carte>
      ) : (
        <Etat charge={charge && !donnees} erreur={erreur}>
          {donnees && (
            <Stack spacing={4} opacity={charge ? 0.6 : 1} transition="opacity .2s">
              <Recommandation donnees={donnees} />
              <SimpleGrid columns={{ base: 1, lg: 3 }} spacing={4} alignItems="start">
                {[...donnees.voies].sort((a, b) => a.rang - b.rang).map((v) => (
                  <Voie key={v.voie} v={v} donnees={donnees}
                    onChoisir={(voie, code) => setParams((x) => ({ ...x, [voie]: code }))} />
                ))}
              </SimpleGrid>
              <Accordion allowToggle>
                <AccordionItem borderWidth="1px" borderColor="bordure" borderRadius="carte" bg="surface">
                  <AccordionButton py={3}>
                    <Box flex="1" textAlign="left">
                      <Text fontSize="sm" fontWeight="700" color="titre">Ajuster mes priorités</Text>
                      <Text fontSize="xs" color="discret">Le salaire compte plus pour vous ? Une formation courte ? Le classement se recalcule.</Text>
                    </Box>
                    <AccordionIcon />
                  </AccordionButton>
                  <AccordionPanel pb={4}>
                    <Priorites valeurs={donnees.priorites} libelles={donnees.libelles}
                      onChange={(p) => setParams((x) => ({ ...x, ...p }))} />
                  </AccordionPanel>
                </AccordionItem>
              </Accordion>
              <Limites limites={[...donnees.limites, donnees.avertissement]} titre="À savoir sur ce classement" />
            </Stack>
          )}
        </Etat>
      )}
    </Box>
  );
}
