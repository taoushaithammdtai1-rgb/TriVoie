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
