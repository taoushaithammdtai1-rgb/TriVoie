import { useEffect, useState } from "react";

export async function lire(chemin, params) {
  const q = params
    ? "?" + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== ""))
    : "";
  const r = await fetch(`/api${chemin}${q}`);
  if (!r.ok) {
    let detail = `${r.status}`;
    try { detail = (await r.json()).detail || detail; } catch { /* réponse non JSON */ }
    throw new Error(detail);
  }
  return r.json();
}

// Charge une ressource de l'API ; recharge quand la clé change. chemin null = rien à charger.
export function useApi(chemin, params) {
  const cle = chemin ? chemin + JSON.stringify(params || {}) : null;
  const [etat, setEtat] = useState({ donnees: null, erreur: null, charge: !!chemin });
  useEffect(() => {
    if (!chemin) { setEtat({ donnees: null, erreur: null, charge: false }); return; }
    let actif = true;
    setEtat((e) => ({ ...e, charge: true, erreur: null }));
    lire(chemin, params)
      .then((d) => actif && setEtat({ donnees: d, erreur: null, charge: false }))
      .catch((e) => actif && setEtat({ donnees: null, erreur: e.message, charge: false }));
    return () => { actif = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cle]);
  return etat;
}

// Envoi JSON (comptes). Le cookie de session circule automatiquement (même origine).
export async function envoyer(chemin, corps, methode = "POST") {
  const r = await fetch(`/api${chemin}`, {
    method: methode, credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: corps === undefined ? undefined : JSON.stringify(corps),
  });
  if (!r.ok) {
    let detail = "Une erreur est survenue. Réessayez.";
    try {
      const d = (await r.json()).detail;
      // Erreur de validation FastAPI (liste) : message générique ; sinon le message français de l'API.
      if (typeof d === "string") detail = d;
      else if (Array.isArray(d)) detail = "Champs invalides : vérifiez votre saisie.";
    } catch { /* réponse non JSON */ }
    const e = new Error(detail);
    e.statut = r.status;
    throw e;
  }
  return r.status === 204 ? null : r.json();
}

// Envoi d'un formulaire avec fichier (dépôt du CV). Même gestion d'erreur qu'envoyer.
export async function envoyerFormulaire(chemin, donnees) {
  const r = await fetch(`/api${chemin}`, { method: "POST", credentials: "same-origin", body: donnees });
  if (!r.ok) {
    let detail = "Une erreur est survenue. Réessayez.";
    try {
      const d = (await r.json()).detail;
      if (typeof d === "string") detail = d;
    } catch { /* réponse non JSON */ }
    const e = new Error(detail);
    e.statut = r.status;
    throw e;
  }
  return r.json();
}
