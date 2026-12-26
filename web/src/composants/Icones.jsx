// Icônes au trait (24 × 24), dessinées en SVG : aucune bibliothèque supplémentaire.
const P = {
  barometre: "M12 21a9 9 0 1 1 9-9M12 12l5-5M3 12h2M12 3v2M19 12h2",
  marche: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  metiers: "M4 7h16v13H4zM9 7V4h6v3M4 12h16",
  mobilite: "M5 6h10l-3-3M19 18H9l3 3M15 6a4 4 0 0 1 4 4v8M9 18a4 4 0 0 1-4-4V6",
  formation: "M3 10l9-5 9 5-9 5zM7 12v5c3 2 7 2 10 0v-5",
  qualite: "M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7zM8.5 12l2.5 2.5 4.5-5",
  projets: "M4 8h16v11H4zM9 8V5h6v3M10 13h4",
  alerte: "M12 4l9 16H3zM12 10v4M12 17h.01",
  soleil: "M12 3v2M12 19v2M5 5l1.5 1.5M17.5 17.5L19 19M3 12h2M19 12h2M5 19l1.5-1.5M17.5 6.5L19 5M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8",
  euro: "M17 6.5A6 6 0 1 0 17 17.5M4 10h9M4 14h9",
  ia: "M8 8h8v8H8zM10 4v4M14 4v4M10 16v4M14 16v4M4 10h4M4 14h4M16 10h4M16 14h4",
  carte: "M9 4L3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14",
  personnes: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7zM2.5 20c.5-3.5 3.2-5.5 6.5-5.5s6 2 6.5 5.5M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.5c2 .6 3.3 2.5 3.5 5.5",
  etoile: "M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z",
  base: "M12 4c4.4 0 8 1.3 8 3s-3.6 3-8 3-8-1.3-8-3 3.6-3 8-3zM4 7v10c0 1.7 3.6 3 8 3s8-1.3 8-3V7M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  horloge: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  info: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 11v5M12 8h.01",
  recherche: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4",
  lune: "M20 14.5A8 8 0 1 1 9.5 4 6.5 6.5 0 0 0 20 14.5z",
  graphique: "M4 19h16M7 16v-4M12 16V8M17 16v-7",
  lien: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1",
  menu: "M4 7h16M4 12h16M4 17h16",
  filtre: "M4 5h16l-6 7.5V19l-4 1.5v-8z",
  utilisateur: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c.6-4 3.8-6.5 8-6.5s7.4 2.5 8 6.5",
  cadenas: "M6 11h12v10H6zM8.5 11V7.5a3.5 3.5 0 0 1 7 0V11M12 15v2",
  oeil: "M2 12s3.5-6.5 10-6.5S22 12 22 12s-3.5 6.5-10 6.5S2 12 2 12zM12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
  oeilBarre: "M3 3l18 18M10.6 6c.5-.1.9-.1 1.4-.1 6.5 0 10 6.1 10 6.1a17 17 0 0 1-3 3.6M6.6 6.7C3.7 8.5 2 12 2 12s3.5 6.5 10 6.5c1.6 0 3-.4 4.2-1M9.9 9.9a3 3 0 0 0 4.2 4.2",
  sortie: "M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10",
  document: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
  croix: "M6 6l12 12M18 6L6 18",
  clic: "M9 9l11 4-4.5 1.5L14 19zM5 3v3M3 5h3M8.5 4.5l1.5 1.5M4.5 8.5L6 10",
  fleche: "M5 12h14M13 6l6 6-6 6",
  cible: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM12 12h.01",
};

export default function Icone({ nom, taille = 20, epaisseur = 1.9 }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth={epaisseur} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"
      style={{ flexShrink: 0 }}>
      <path d={P[nom] || P.graphique} />
    </svg>
  );
}

// Icône choisie d'après le libellé d'un indicateur.
export function iconePour(libelle = "") {
  const l = libelle.toLowerCase();
  const regles = [
    [/difficile|tension|anomal/, "alerte"], [/saison/, "soleil"], [/salaire|prix|écart|€/, "euro"],
    [/ia\b|intelligence/, "ia"], [/projet|recrutement/, "projets"], [/formation|organisme|distance/, "formation"],
    [/passerelle|mobilit|mènent|proximité/, "mobilite"], [/compétence/, "etoile"], [/cadre|statut/, "personnes"],
    [/métier|famille|lien/, "metiers"], [/couverture|territ|départ|région/, "carte"],
    [/import/, "horloge"], [/ligne|taux|enregistr|source|licence/, "base"],
  ];
  return (regles.find(([r]) => r.test(l)) || [null, "graphique"])[1];
}
