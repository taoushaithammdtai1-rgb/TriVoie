// Formats français. Une valeur absente s'affiche « n.d. », jamais 0.
const nf = new Intl.NumberFormat("fr-FR");
export const ND = "n.d.";
export const nombre = (v) => (v === null || v === undefined ? ND : nf.format(v));
export const pct = (v) => (v === null || v === undefined ? ND : `${nf.format(v)} %`);
export const euros = (v) => (v === null || v === undefined ? ND : `${nf.format(Math.round(v))} €`);
export const heures = (v) => (v === null || v === undefined ? ND : `${nf.format(v)} h`);
export const date = (v) => {
  if (!v) return ND;
  const d = new Date(v.length === 10 ? `${v}T12:00:00` : v);
  return d.toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
};
export const dateHeure = (v) =>
  v ? new Date(v).toLocaleString("fr-FR", { dateStyle: "medium", timeStyle: "short" }) : ND;
