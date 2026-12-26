import { useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertDialog, AlertDialogBody, AlertDialogContent, AlertDialogFooter, AlertDialogHeader, AlertDialogOverlay,
  Alert, AlertIcon, Box, Button, Grid, SimpleGrid, Stack, Text, useDisclosure, useToast,
} from "@chakra-ui/react";
import { EnTete, Panneau } from "../../composants/base.jsx";
import { useCompte } from "../../compte.jsx";
import { usePortee } from "../../filtres.jsx";
import { dateHeure } from "../../format.js";
import { ChampMotDePasse, Erreur, Longueur } from "./Formulaire.jsx";

const HORS = "page de compte";

function Ligne({ libelle, valeur }) {
  return (
    <Box py={2.5} borderBottomWidth="1px" borderColor="bordure">
      <Text fontSize="13px" fontWeight="600" color="discret">{libelle}</Text>
      <Text fontSize="sm" color="texte" mt={0.5}>{valeur}</Text>
    </Box>
  );
}

function ChangerMotDePasse() {
  const { changerMotDePasse } = useCompte();
  const toast = useToast();
  const [actuel, setActuel] = useState("");
  const [nouveau, setNouveau] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const valider = async (e) => {
    e.preventDefault();
    setErreur(""); setEnvoi(true);
    try {
      await changerMotDePasse(actuel, nouveau);
      setActuel(""); setNouveau("");
      toast({ status: "success", title: "Mot de passe changé", description: "Vos autres sessions ont été fermées.", duration: 4000 });
    } catch (x) {
      setErreur(x.message);
    } finally {
      setEnvoi(false);
    }
  };
  return (
    <Panneau titre="Changer de mot de passe" sousTitre="Les autres appareils connectés seront déconnectés.">
      <form onSubmit={valider} noValidate>
        <Erreur message={erreur} />
        <Stack spacing={4}>
          <ChampMotDePasse id="actuel" label="Mot de passe actuel" valeur={actuel} onChange={setActuel} />
          <Box>
            <ChampMotDePasse id="nouveau" label="Nouveau mot de passe" valeur={nouveau} onChange={setNouveau} autoComplete="new-password" />
            <Longueur mdp={nouveau} />
          </Box>
          <Button type="submit" variant="brand" alignSelf="flex-start" isLoading={envoi} isDisabled={!actuel || nouveau.length < 12}>
            Enregistrer</Button>
        </Stack>
      </form>
    </Panneau>
  );
}

function Supprimer() {
  const { supprimer } = useCompte();
  const naviguer = useNavigate();
  const dialogue = useDisclosure();
  const annuler = useRef(null);
  const [mdp, setMdp] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const confirmer = async () => {
    setErreur(""); setEnvoi(true);
    try {
      await supprimer(mdp);
      naviguer("/barometre", { replace: true });
    } catch (x) {
      setErreur(x.message);
      setEnvoi(false);
    }
  };
  return (
    <Panneau titre="Supprimer mon compte" sousTitre="Suppression définitive de votre compte et de toutes vos données.">
      <Button variant="outline" colorScheme="red" onClick={dialogue.onOpen}>Supprimer mon compte</Button>
      <AlertDialog isOpen={dialogue.isOpen} leastDestructiveRef={annuler} onClose={dialogue.onClose} isCentered>
        <AlertDialogOverlay>
          <AlertDialogContent mx={4}>
            <AlertDialogHeader fontSize="lg">Supprimer définitivement le compte ?</AlertDialogHeader>
            <AlertDialogBody>
              <Alert status="warning" fontSize="sm" mb={4} borderRadius="6px"><AlertIcon />
                Cette action est irréversible : votre compte et vos données seront effacés.</Alert>
              <Erreur message={erreur} />
              <ChampMotDePasse id="confirmer-mdp" label="Votre mot de passe, pour confirmer" valeur={mdp} onChange={setMdp} />
            </AlertDialogBody>
            <AlertDialogFooter gap={2}>
              <Button ref={annuler} variant="light" onClick={dialogue.onClose}>Annuler</Button>
              <Button colorScheme="red" onClick={confirmer} isLoading={envoi} isDisabled={!mdp}>Supprimer</Button>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialogOverlay>
      </AlertDialog>
    </Panneau>
  );
}

export default function MonCompte() {
  usePortee({ region: HORS, dep: HORS, fap: HORS, metier: HORS });
  const { utilisateur: u, deconnecter } = useCompte();
  const naviguer = useNavigate();
  return (
    <Box>
      <EnTete titre="Mon compte" description="Les données que TriVoie garde sur vous, votre mot de passe et la suppression du compte.">
        <Button variant="light" onClick={async () => { await deconnecter(); naviguer("/barometre"); }}>Se déconnecter</Button>
      </EnTete>
      <Grid templateColumns={{ base: "minmax(0,1fr)", xl: "repeat(2, minmax(0,1fr))" }} gap={4}>
        <Panneau titre="Mes données" sousTitre="Tout ce qui est enregistré sur vous (le mot de passe est stocké chiffré).">
          <SimpleGrid columns={1}>
            <Ligne libelle="Adresse e-mail" valeur={u.email} />
            <Ligne libelle="Nom affiché" valeur={u.nom || "—"} />
            <Ligne libelle="Compte créé le" valeur={dateHeure(u.date_creation)} />
            <Ligne libelle="Accord donné le" valeur={dateHeure(u.date_consentement)} />
            <Ligne libelle="Dernière connexion" valeur={u.derniere_connexion ? dateHeure(u.derniere_connexion) : "—"} />
          </SimpleGrid>
        </Panneau>
        <Stack spacing={4}>
          <ChangerMotDePasse />
          <Supprimer />
        </Stack>
      </Grid>
    </Box>
  );
}
