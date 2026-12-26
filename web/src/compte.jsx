import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { Flex, Spinner } from "@chakra-ui/react";
import { envoyer } from "./api.js";

// Utilisateur connecté (ou null), lu au démarrage depuis la session (cookie httpOnly).
const Contexte = createContext(null);

export function CompteProvider({ children }) {
  const [utilisateur, setUtilisateur] = useState(null);
  const [pret, setPret] = useState(false);

  const recharger = useCallback(async () => {
    try {
      const r = await fetch("/api/compte/moi", { credentials: "same-origin" });
      setUtilisateur(r.ok ? await r.json() : null);
    } catch {
      setUtilisateur(null);
    } finally {
      setPret(true);
    }
  }, []);
  useEffect(() => { recharger(); }, [recharger]);

  const valeur = useMemo(() => ({
    utilisateur, pret, recharger,
    connecter: async (email, mot_de_passe) => setUtilisateur(await envoyer("/compte/connexion", { email, mot_de_passe })),
    inscrire: async (champs) => setUtilisateur(await envoyer("/compte/inscription", champs)),
    deconnecter: async () => { await envoyer("/compte/deconnexion"); setUtilisateur(null); },
    changerMotDePasse: (actuel, nouveau) => envoyer("/compte/mot-de-passe", { actuel, nouveau }),
    supprimer: async (mot_de_passe) => { await envoyer("/compte/suppression", { mot_de_passe }); setUtilisateur(null); },
  }), [utilisateur, pret, recharger]);
  return <Contexte.Provider value={valeur}>{children}</Contexte.Provider>;
}

export function useCompte() {
  return useContext(Contexte);
}

// Page réservée aux utilisateurs connectés : sinon, renvoi vers la connexion puis retour ici.
export function Protege({ children }) {
  const { utilisateur, pret } = useCompte();
  const { pathname, search } = useLocation();
  if (!pret) return <Flex justify="center" py={20}><Spinner color="accent" /></Flex>;
  if (!utilisateur) return <Navigate to={`/connexion?suivant=${encodeURIComponent(pathname + search)}`} replace />;
  return children;
}

// Adresse de retour après connexion : seulement un chemin interne (pas de redirection ouverte).
export function suivantSur(search, defaut = "/ma-voie/cv") {
  const s = new URLSearchParams(search).get("suivant");
  return s && s.startsWith("/") && !s.startsWith("//") ? s : defaut;
}
