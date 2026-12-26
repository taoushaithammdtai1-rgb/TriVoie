import { useState } from "react";
import { Link as RouterLink, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Button, FormControl, FormLabel, Input, Link, Stack } from "@chakra-ui/react";
import { suivantSur, useCompte } from "../../compte.jsx";
import { usePortee } from "../../filtres.jsx";
import { CadreCompte, ChampMotDePasse, Erreur } from "./Formulaire.jsx";

const HORS = "page de compte";

export default function Connexion() {
  usePortee({ region: HORS, dep: HORS, fap: HORS, metier: HORS });
  const { utilisateur, connecter } = useCompte();
  const { search } = useLocation();
  const naviguer = useNavigate();
  const [email, setEmail] = useState("");
  const [mdp, setMdp] = useState("");
  const [erreur, setErreur] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const suivant = suivantSur(search);
  if (utilisateur) return <Navigate to={suivant} replace />;

  const valider = async (e) => {
    e.preventDefault();
    setErreur(""); setEnvoi(true);
    try {
      await connecter(email, mdp);
      naviguer(suivant, { replace: true });
    } catch (x) {
      setErreur(x.message);
      setMdp("");
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <CadreCompte titre="Connexion" sousTitre="Accédez à votre profil et à vos voies de reconversion."
      pied={<>Pas encore de compte ? <Link as={RouterLink} to={`/inscription${search}`} color="accent" fontWeight="600">Créer un compte</Link></>}>
      <form onSubmit={valider} noValidate>
        <Erreur message={erreur} />
        <Stack spacing={4}>
          <FormControl isRequired>
            <FormLabel htmlFor="email">Adresse e-mail</FormLabel>
            <Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)}
              autoComplete="email" maxLength={254} h="42px" fontSize="16px" autoFocus />
          </FormControl>
          <ChampMotDePasse id="mdp" label="Mot de passe" valeur={mdp} onChange={setMdp} />
          <Button type="submit" variant="brand" h="44px" isLoading={envoi} loadingText="Connexion…"
            isDisabled={!email || !mdp}>Se connecter</Button>
        </Stack>
      </form>
    </CadreCompte>
  );
}
