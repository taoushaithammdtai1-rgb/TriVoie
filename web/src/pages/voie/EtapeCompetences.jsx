import { useEffect, useState } from "react";
import { Link as RouterLink, useNavigate } from "react-router-dom";
import { Alert, AlertIcon, Box, Button, Flex, Spinner, Text } from "@chakra-ui/react";
import { Carte, EnTete } from "../../composants/base.jsx";
import Etapes from "../../composants/Etapes.jsx";
import { lire } from "../../api.js";
import { useCompte } from "../../compte.jsx";
import { usePortee } from "../../filtres.jsx";
import { HORS, Validation } from "./profil.jsx";

// Étape 2 : vérifier le métier et les compétences trouvés dans le CV.
export default function EtapeCompetences() {
  usePortee({ region: HORS, dep: HORS, fap: HORS, metier: HORS });
  const { recharger } = useCompte();
  const naviguer = useNavigate();
  const [profil, setProfil] = useState(null);
  const [erreur, setErreur] = useState("");
  useEffect(() => { lire("/profil").then(setProfil).catch((e) => setErreur(e.message)); }, []);

  const valide = async () => { await recharger(); naviguer("/ma-voie/voies"); };

  return (
    <Box>
      <Etapes actuelle={2} />
      <EnTete titre="Vos compétences" description="Voici ce que nous avons trouvé dans votre CV. Corrigez si besoin : les trois voies sont calculées à partir de cette liste." />
      {erreur && <Alert status="error" fontSize="sm" mb={4}><AlertIcon />{erreur}</Alert>}
      {!profil && !erreur && <Flex justify="center" py={16}><Spinner color="accent" /></Flex>}
      {profil && !profil.cv && (
        <Carte maxW="640px">
          <Text fontWeight="600" color="titre">Vous n'avez pas encore déposé de CV.</Text>
          <Text fontSize="sm" color="discret" mt={1}>C'est la première étape : vos compétences en sont tirées.</Text>
          <Button as={RouterLink} to="/ma-voie/cv" variant="brand" mt={4}>Déposer mon CV</Button>
        </Carte>
      )}
      {profil?.cv && <Validation key={profil.cv.date_depot} profil={profil} onValide={valide} />}
    </Box>
  );
}
