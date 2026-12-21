import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useApi } from "./api.js";

// Filtres communs à toutes les pages, gardés dans l'adresse (?region=11&dep=75&fap=L0X60&metier=M1607) :
// on peut partager un lien, revenir en arrière, et les filtres suivent d'une page à l'autre.
export const CLES = ["region", "dep", "fap", "metier"];
export const NOMS = { region: "Région", dep: "Département", fap: "Famille professionnelle", metier: "Métier" };

const Contexte = createContext(null);

export function FiltresProvider({ children }) {
  const refs = useApi("/references");
  // Portée des filtres sur la page affichée : { cle: true } ou { cle: "raison de l'absence d'effet" }.
  const [portee, setPortee] = useState({});
  const index = useMemo(() => {
    const d = refs.donnees;
    if (!d) return null;
    const par = (liste, cle) => new Map(liste.map((x) => [x[cle], x]));
    return {
      regions: par(d.regions, "code_region"), deps: par(d.departements, "code_departement"),
      faps: par(d.faps, "code_fap"), metiers: par(d.metiers, "code_rome"),
    };
  }, [refs.donnees]);
  const valeur = useMemo(() => ({ refs: refs.donnees, erreur: refs.erreur, index, portee, setPortee }),
    [refs.donnees, refs.erreur, index, portee]);
  return <Contexte.Provider value={valeur}>{children}</Contexte.Provider>;
}

// Libellé lisible d'un filtre.
export function libelleFiltre(index, cle, code) {
  if (!code) return "";
  if (!index) return code;
  if (cle === "region") return index.regions.get(code)?.libelle ?? code;
  if (cle === "dep") { const d = index.deps.get(code); return d ? `${d.libelle} (${code})` : code; }
  if (cle === "fap") { const f = index.faps.get(code); return f ? `${f.libelle} (${code})` : code; }
  if (cle === "metier") { const m = index.metiers.get(code); return m ? m.libelle : code; }
  return code;
}

export function useFiltres() {
  const ctx = useContext(Contexte);
  const [params, setParams] = useSearchParams();
  const f = Object.fromEntries(CLES.map((k) => [k, params.get(k) || ""]));
  const { index } = ctx;

  // Règle de cohérence entre filtres, puis écrit l'adresse (les autres paramètres sont gardés).
  const regler = useCallback((patch) => {
    setParams((actuels) => {
      const avant = Object.fromEntries(CLES.map((k) => [k, actuels.get(k) || ""]));
      const n = { ...avant, ...patch };
      if (index) {
        // Un département impose sa région ; une autre région retire le département.
        if (patch.dep) n.region = index.deps.get(patch.dep)?.code_region || n.region;
        if ("region" in patch && !patch.dep && n.dep && index.deps.get(n.dep)?.code_region !== n.region) n.dep = "";
        // Un métier impose sa famille FAP (s'il en a une) ; le retirer retire cette famille.
        if ("metier" in patch) {
          const fapDe = (c) => index.metiers.get(c)?.code_fap || "";
          if (patch.metier) n.fap = fapDe(patch.metier) || ("fap" in patch ? patch.fap : "");
          else if (avant.metier && avant.fap === fapDe(avant.metier) && !("fap" in patch)) n.fap = "";
        }
        // Une autre famille que celle du métier retire le métier.
        if ("fap" in patch && !("metier" in patch) && n.metier && index.metiers.get(n.metier)?.code_fap !== n.fap) n.metier = "";
      }
      const suivants = new URLSearchParams(actuels);
      CLES.forEach((k) => (n[k] ? suivants.set(k, n[k]) : suivants.delete(k)));
      return suivants;
    }, { replace: true });
  }, [index, setParams]);

  // Bascule : cliquer de nouveau sur l'élément sélectionné retire le filtre.
  const basculer = useCallback((cle, code) => regler({ [cle]: f[cle] === code ? "" : code }), [regler, f]);

  return {
    ...f, filtres: f, regler, basculer,
    retirer: (cle) => regler({ [cle]: "" }),
    effacer: () => regler({ region: "", dep: "", fap: "", metier: "" }),
    actifs: CLES.filter((k) => f[k]),
    refs: ctx.refs, erreurRefs: ctx.erreur, index,
    libelle: (cle, code = f[cle]) => libelleFiltre(index, cle, code),
  };
}

// Une page déclare l'effet de chaque filtre chez elle : true, ou la raison de l'absence d'effet.
export function usePortee(portee) {
  const { setPortee } = useContext(Contexte);
  const cle = JSON.stringify(portee);
  useEffect(() => { setPortee(portee); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [cle]);
}

export function usePorteeActuelle() {
  return useContext(Contexte).portee;
}

// Paramètres de filtre de l'adresse actuelle, pour les liens du menu.
export function rechercheFiltres(search) {
  const p = new URLSearchParams(search);
  const garde = new URLSearchParams();
  CLES.forEach((k) => p.get(k) && garde.set(k, p.get(k)));
  const s = garde.toString();
  return s ? `?${s}` : "";
}

// Filtres actuels avec un autre métier (et sa famille FAP), pour un lien vers une autre page.
export function rechercheAvecMetier(search, code, index) {
  const p = new URLSearchParams(rechercheFiltres(search));
  p.set("metier", code);
  const fap = index?.metiers.get(code)?.code_fap;
  if (fap) p.set("fap", fap); else p.delete("fap");
  return `?${p.toString()}`;
}
