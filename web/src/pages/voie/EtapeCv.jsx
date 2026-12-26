import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, AlertIcon, Box, Button, Flex, Spinner, Stack, Text } from "@chakra-ui/react";
import { EnTete } from "../../composants/base.jsx";
import Etapes from "../../composants/Etapes.jsx";
import Icone from "../../composants/Icones.jsx";
import { lire } from "../../api.js";
import { useCompte } from "../../compte.jsx";
import { usePortee } from "../../filtres.jsx";
import { Depot, FichierCv, HORS } from "./profil.jsx";

// Étape 1 : déposer le CV (ou voir celui déjà enregistré).
export default function EtapeCv() {
  usePortee({ region: HORS, dep: HORS, fap: HORS, metier: HORS });
  const { recharger } = useCompte();
  const naviguer = useNavigate();
  const [profil, setProfil] = useState(null);
  const [erreur, setErreur] = useState("");
  const [remplacer, setRemplacer] = useState(false);
  useEffect(() => { lire("/profil").then(setProfil).catch((e) => setErreur(e.message)); }, []);

  const depose = async () => { await recharger(); naviguer("/ma-voie/competences"); };
  const supprime = async () => { setProfil({ cv: null, llm_configure: profil.llm_configure }); await recharger(); };

  return (
    <Box>
      <Etapes actuelle={1} />
      <EnTete titre="Votre CV" description="TriVoie y cherche votre métier et vos compétences. Vos nom, adresse, courriel et téléphone sont masqués avant la lecture." />
      {erreur && <Alert status="error" fontSize="sm" mb={4}><AlertIcon />{erreur}</Alert>}
      {!profil && !erreur && <Flex justify="center" py={16}><Spinner color="accent" /></Flex>}
      {profil && (!profil.cv || remplacer) && (
        <Depot llm={profil.llm_configure} onAnnuler={remplacer ? () => setRemplacer(false) : null} onFait={depose} />
      )}
      {profil?.cv && !remplacer && (
        <Stack spacing={4} maxW="760px">
          <FichierCv profil={profil} onRemplacer={() => setRemplacer(true)} onSupprime={supprime} />
          <Flex justify="flex-end" gap={3} align="center">
            <Text fontSize="sm" color="discret">Votre CV est enregistré.</Text>
            <Button variant="brand" size="lg" onClick={() => naviguer("/ma-voie/competences")}
              rightIcon={<Icone nom="fleche" taille={18} />}>Continuer</Button>
          </Flex>
        </Stack>
      )}
    </Box>
  );
}
