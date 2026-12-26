import { useState } from "react";
import { Link as RouterLink, Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  Box, Button, Checkbox, FormControl, FormErrorMessage, FormHelperText, FormLabel, Input, Link, ListItem, Stack, Text,
  UnorderedList,
} from "@chakra-ui/react";
import { suivantSur, useCompte } from "../../compte.jsx";
import { usePortee } from "../../filtres.jsx";
import { CadreCompte, ChampMotDePasse, Erreur, Longueur } from "./Formulaire.jsx";

const HORS = "page de compte";
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/;

export default function Inscription() {
  usePortee({ region: HORS, dep: HORS, fap: HORS, metier: HORS });
  const { utilisateur, inscrire } = useCompte();
  const { search } = useLocation();
  const naviguer = useNavigate();
  const [c, setC] = useState({ email: "", nom: "", mdp: "", confirmation: "", accord: false });
  const [vu, setVu] = useState(false);
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const suivant = suivantSur(search);
  if (utilisateur) return <Navigate to={suivant} replace />;

  const maj = (k) => (v) => setC((x) => ({ ...x, [k]: v }));
  const fautes = {
    email: !EMAIL.test(c.email.trim()) ? "Adresse e-mail invalide." : null,
    mdp: c.mdp.length < 12 ? "Au moins 12 caractères." : null,
    confirmation: c.confirmation !== c.mdp ? "Les deux mots de passe sont différents." : null,
    accord: !c.accord ? "Votre accord est nécessaire." : null,
  };
  const valide = !Object.values(fautes).some(Boolean);

  const valider = async (e) => {
    e.preventDefault();
    setVu(true);
    if (!valide) return;
    setErreur(""); setEnvoi(true);
    try {
      await inscrire({ email: c.email.trim(), nom: c.nom.trim() || null, mot_de_passe: c.mdp, consentement: true });
      naviguer(suivant, { replace: true });
    } catch (x) {
      setErreur(x.message);
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <CadreCompte titre="Créer un compte" sousTitre="Gratuit. Vos données restent dans TriVoie et vous pouvez les supprimer à tout moment."
      pied={<>Déjà un compte ? <Link as={RouterLink} to={`/connexion${search}`} color="accent" fontWeight="600">Se connecter</Link></>}>
      <form onSubmit={valider} noValidate>
        <Erreur message={erreur} />
        <Stack spacing={4}>
          <FormControl isRequired isInvalid={vu && !!fautes.email}>
            <FormLabel htmlFor="email">Adresse e-mail</FormLabel>
            <Input id="email" type="email" value={c.email} onChange={(e) => maj("email")(e.target.value)}
              autoComplete="email" maxLength={254} h="42px" fontSize="16px" autoFocus />
            <FormErrorMessage>{fautes.email}</FormErrorMessage>
          </FormControl>
          <FormControl>
            <FormLabel htmlFor="nom">Prénom ou nom affiché (facultatif)</FormLabel>
            <Input id="nom" value={c.nom} onChange={(e) => maj("nom")(e.target.value)} autoComplete="given-name"
              maxLength={80} h="42px" fontSize="16px" />
            <FormHelperText fontSize="xs">Sert seulement à vous saluer.</FormHelperText>
          </FormControl>
          <Box>
            <ChampMotDePasse id="mdp" label="Mot de passe" valeur={c.mdp} onChange={maj("mdp")} autoComplete="new-password"
              erreur={vu ? fautes.mdp : null} />
            <Longueur mdp={c.mdp} />
          </Box>
          <ChampMotDePasse id="confirmation" label="Confirmer le mot de passe" valeur={c.confirmation} onChange={maj("confirmation")}
            autoComplete="new-password" erreur={vu || c.confirmation ? fautes.confirmation : null} />
          <FormControl isRequired isInvalid={vu && !!fautes.accord}>
            <Box borderWidth="1px" borderColor="bordure" borderRadius="6px" bg="surface2" p={3} fontSize="xs" color="discret">
              <Text fontWeight="600" color="texte" mb={1}>Ce que TriVoie enregistre</Text>
              <UnorderedList spacing={0.5} ms={4}>
                <ListItem>votre adresse e-mail et, si vous le donnez, votre nom ;</ListItem>
                <ListItem>votre mot de passe sous forme chiffrée (jamais lisible) ;</ListItem>
                <ListItem>la date de création du compte et de votre dernière connexion.</ListItem>
              </UnorderedList>
              <Text mt={1}>Rien n'est transmis à un tiers. Vous pouvez consulter et supprimer vos données depuis « Mon compte ».</Text>
            </Box>
            <Checkbox mt={3} isChecked={c.accord} onChange={(e) => maj("accord")(e.target.checked)} colorScheme="brand" alignItems="flex-start">
              <Text fontSize="sm">J'accepte que TriVoie enregistre ces données pour gérer mon compte.</Text>
            </Checkbox>
            <FormErrorMessage>{fautes.accord}</FormErrorMessage>
          </FormControl>
          <Button type="submit" variant="brand" h="44px" isLoading={envoi} loadingText="Création…">Créer mon compte</Button>
        </Stack>
      </form>
    </CadreCompte>
  );
}
