// Logo TriVoie : un panneau directionnel. Trois voies (bleu, vert, ambre) se rejoignent en une flèche.
export default function Marque({ taille = 34 }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 40 40" aria-hidden="true">
      <rect width="40" height="40" rx="8" fill="#1F7FBF" />
      <rect x="2.5" y="2.5" width="35" height="35" rx="5.5" fill="none" stroke="#fff" strokeWidth="1.6" />
      <path d="M9 11.5c5.5 0 7.5 8.5 12.5 8.5" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" />
      <path d="M9 20h12.5" fill="none" stroke="#7FD3A8" strokeWidth="3" strokeLinecap="round" />
      <path d="M9 28.5c5.5 0 7.5-8.5 12.5-8.5" fill="none" stroke="#F5C063" strokeWidth="3" strokeLinecap="round" />
      <path d="M21.5 20h8.5M26 15.5l4.5 4.5-4.5 4.5" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
