import { useEffect, useRef, useState } from "react";
import * as echarts from "echarts";
import { Box, Text, useColorMode } from "@chakra-ui/react";
import { nombre } from "../format.js";

// Couleurs des graphiques, charte TriVoie. C.clair = barre de fond (« total »), assombrie en mode sombre.
// C.sel = turquoise : l'élément sélectionné par un filtre, partout.
export const C = {
  brand: "#1F7FBF", cyan: "#0FA3A3", clair: "#DCE6F0", vert: "#2E9467", orange: "#E0962A",
  rouge: "#C8424F", violet: "#6C5BB8", gris: "#8795A6", marine: "#0B2545", sel: "#0FA3A3",
};
export const PALETTE = [C.brand, C.cyan, C.orange, C.violet, C.rouge, C.vert, C.gris, "#7FB3DB"];
const POLICE = "'IBM Plex Sans', system-ui, sans-serif";

// Met en évidence les éléments sélectionnés : couleur de sélection, les autres atténués.
// valeurs : nombres ; estSel(i) : vrai pour un élément sélectionné.
export function marquer(valeurs, estSel, { couleur, attenuer = true } = {}) {
  const aucun = !valeurs.some((_, i) => estSel(i));
  return valeurs.map((v, i) => {
    if (aucun) return v;
    const sel = estSel(i);
    return { value: v, itemStyle: sel ? { color: couleur || C.sel } : attenuer ? { opacity: 0.35 } : {} };
  });
}

// Libellés d'axe : le sélectionné en gras.
export function libellesMarques(estSel) {
  return { formatter: (v, i) => (estSel(i) ? `{sel|${v}}` : v), rich: { sel: { fontWeight: 700, color: C.sel } } };
}

function base(sombre) {
  const texte = sombre ? "#B4BFCC" : "#5B6B7F";
  const grille = sombre ? "rgba(180, 191, 204, 0.14)" : "#E6EAF0";
  return {
    color: PALETTE,
    textStyle: { fontFamily: POLICE, color: texte },
    grid: { left: 12, right: 28, top: 20, bottom: 8, containLabel: true },
    tooltip: {
      backgroundColor: sombre ? "#ffffff" : "#0B2545", borderWidth: 0, padding: [8, 12],
      extraCssText: "border-radius:6px;box-shadow:0 8px 24px rgba(11,37,69,.18);",
      textStyle: { color: sombre ? "#0B2545" : "#ffffff", fontSize: 12, fontFamily: POLICE },
      valueFormatter: (v) => (typeof v === "number" ? nombre(v) : v),
    },
    legend: { textStyle: { color: texte }, icon: "roundRect", itemWidth: 10, itemHeight: 10, itemGap: 16 },
    _axe: { axisLine: { show: false }, axisTick: { show: false },
            splitLine: { lineStyle: { color: grille } },
            axisLabel: { color: texte, fontSize: 12 } },
    _texteFort: sombre ? "#ffffff" : "#0B2545",
    _clair: sombre ? "rgba(255, 255, 255, 0.10)" : C.clair,
  };
}

// Barres : coins légèrement arrondis côté valeur ; couleur claire adaptée au thème.
function peindre(s, b, horizontal) {
  if (s.type !== "bar") return s;
  const couleur = s.itemStyle?.color ?? s.color;
  const rayon = s.stack ? 0 : horizontal ? [0, 3, 3, 0] : [3, 3, 0, 0];
  const nouvelle = couleur === C.clair ? b._clair : couleur;
  const sortie = { ...s, itemStyle: { borderRadius: rayon, ...(s.itemStyle || {}), color: nouvelle } };
  delete sortie.color;
  return sortie;
}

function habiller(option, b) {
  const axes = (a) => (a === undefined ? a : (Array.isArray(a) ? a : [a]).map((x) => ({
    ...b._axe, ...x,
    axisLabel: { ...b._axe.axisLabel, ...(x.type === "value" ? { formatter: (v) => nombre(v) } : {}), ...(x.axisLabel || {}) },
    splitLine: { ...b._axe.splitLine, ...(x.type === "category" ? { show: false } : {}), ...(x.splitLine || {}) },
    nameTextStyle: { color: b._axe.axisLabel.color },
  })));
  const { _axe, _texteFort, _clair, ...reste } = b;
  const yCat = [].concat(option.yAxis || []).some((y) => y?.type === "category");
  const series = (option.series || []).map((s) => {
    const t = s.label && s.type !== "treemap" && s.type !== "map"
      ? { ...s, label: { color: _texteFort, fontWeight: 600, textBorderWidth: 0, ...s.label } } : s;
    return peindre(t, b, yCat);
  });
  return {
    ...reste, ...option, series,
    tooltip: option.tooltip === false ? undefined : { ...reste.tooltip, ...(option.tooltip || {}) },
    legend: option.legend ? { ...reste.legend, ...option.legend } : undefined,
    grid: { ...reste.grid, ...(option.grid || {}) },
    xAxis: axes(option.xAxis), yAxis: axes(option.yAxis),
  };
}

// Graphique ECharts qui suit la largeur de son conteneur et le thème clair / sombre.
// onClic rend le graphique cliquable (curseur main sur les éléments).
export default function Graphique({ option, hauteur = 320, onClic, vide, label }) {
  const ref = useRef(null);
  const graph = useRef(null);
  const { colorMode } = useColorMode();
  const clic = useRef(onClic);
  clic.current = onClic;

  useEffect(() => {
    const g = echarts.init(ref.current, null, { renderer: "canvas" });
    graph.current = g;
    g.on("click", (p) => clic.current && clic.current(p));
    const ro = new ResizeObserver(() => g.resize());
    ro.observe(ref.current);
    // Les libellés sont mesurés avec la police : on recalcule une fois IBM Plex Sans chargée.
    document.fonts?.ready.then(() => !g.isDisposed() && g.resize({ animation: { duration: 0 } }));
    return () => { ro.disconnect(); g.dispose(); };
  }, []);

  useEffect(() => {
    if (!graph.current || !option) return;
    const o = habiller(option, base(colorMode === "dark"));
    if (!onClic) o.series = o.series.map((s) => ({ ...s, cursor: "default" }));
    graph.current.setOption(o, true);
  }, [option, colorMode, !onClic]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Box position="relative" w="100%" h={`${hauteur}px`} role={label ? "img" : undefined} aria-label={label}>
      <Box ref={ref} w="100%" h="100%" />
      {vide && (
        <Text position="absolute" inset={0} display="flex" alignItems="center" justifyContent="center"
          color="discret" fontSize="sm" textAlign="center" px={6}>{vide}</Text>
      )}
    </Box>
  );
}

// Contours des départements (IGN Admin Express, via france-geojson), chargés une seule fois.
let promesseGeo = null;
function chargerGeo() {
  if (!promesseGeo) promesseGeo = fetch("/geo/departements.geojson").then((r) => r.json());
  return promesseGeo;
}

// Carte choroplèthe des départements. lignes : [{code_departement, libelle, [champ]}].
// codes : ne montrer que ces départements (zoom sur une région).
// selection : départements à entourer (filtre actif) ; onClic(code) au clic sur un département.
export function CarteFrance({ lignes, champ, libelleValeur, hauteur = 420, codes, selection = [], onClic, format = nombre }) {
  const [nomCarte, setNomCarte] = useState(null);
  const sombre = useColorMode().colorMode === "dark";
  const cleCodes = codes ? [...codes].sort().join(",") : "france";

  useEffect(() => {
    let actif = true;
    chargerGeo().then((geo) => {
      const nom = `dep-${cleCodes}`;
      if (!echarts.getMap(nom)) {
        const garder = codes ? new Set(codes) : null;
        echarts.registerMap(nom, {
          ...geo, features: geo.features.filter((f) => !garder || garder.has(f.properties.code)),
        });
      }
      if (actif) setNomCarte(nom);
    });
    return () => { actif = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cleCodes]);

  const choisis = new Set(selection.filter(Boolean));
  const valeurs = (lignes || []).map((l) => l[champ]).filter((v) => v !== null && v !== undefined);
  const horsCarte = (lignes || []).filter((l) => /^97/.test(l.code_departement));
  const contour = sombre ? "#071A31" : "#ffffff";
  const option = nomCarte && {
    tooltip: {
      trigger: "item",
      formatter: (p) => `<b>${p.data?.libelle ?? p.name}</b> (${p.name})<br/>${libelleValeur} : ${
        p.data ? format(p.data.value) : "n.d."}${onClic ? "<br/><span style='opacity:.7'>Cliquer pour filtrer</span>" : ""}`,
    },
    visualMap: {
      min: valeurs.length ? Math.min(...valeurs) : 0, max: valeurs.length ? Math.max(...valeurs) : 1,
      orient: "horizontal", left: "center", bottom: 0, itemWidth: 10, itemHeight: 160,
      calculable: true, text: ["élevé", "faible"],
      inRange: { color: sombre ? ["#0F3359", "#1D5F94", "#3F95CF", "#A3CDEC"] : ["#EAF4FB", "#A3CDEC", "#3F95CF", "#12537F", "#0B2545"] },
      textStyle: { color: sombre ? "#B4BFCC" : "#5B6B7F" },
      formatter: (v) => format(Math.round(v * 10) / 10),
    },
    series: [{
      type: "map", map: nomCarte, nameProperty: "code", roam: false, top: 8, bottom: 44,
      cursor: onClic ? "pointer" : "default",
      itemStyle: { borderColor: contour, borderWidth: 0.7, areaColor: sombre ? "#0F3359" : "#E6EAF0" },
      emphasis: { label: { show: false }, itemStyle: { areaColor: "#F2C14E", borderColor: C.marine, borderWidth: 1 } },
      select: { disabled: true },
      data: (lignes || []).map((l) => {
        const sel = choisis.has(l.code_departement);
        return {
          name: l.code_departement, value: l[champ], libelle: l.libelle,
          ...(sel ? {
            itemStyle: { borderColor: C.sel, borderWidth: 3 },
            label: { show: choisis.size === 1, formatter: l.libelle, color: sombre ? "#fff" : C.marine, fontWeight: 700, fontSize: 12,
              backgroundColor: sombre ? "rgba(7,26,49,.85)" : "rgba(255,255,255,.9)", padding: [3, 6], borderRadius: 4 },
          } : {}),
        };
      }),
    }],
  };
  return (
    <>
      <Graphique option={option} hauteur={hauteur} onClic={onClic ? (p) => p.name && onClic(p.name) : undefined}
        label={`Carte des départements : ${libelleValeur}`} />
      {horsCarte.length > 0 && (
        <Text fontSize="xs" color="discret" mt={1}>
          Hors carte (outre-mer) : {horsCarte.map((l, i) => (
            <Text as="span" key={l.code_departement} cursor={onClic ? "pointer" : undefined}
              fontWeight={choisis.has(l.code_departement) ? 700 : undefined}
              color={choisis.has(l.code_departement) ? "selection" : undefined}
              onClick={onClic ? () => onClic(l.code_departement) : undefined}>
              {i ? " · " : ""}{l.libelle} {format(l[champ])}</Text>
          ))}
        </Text>
      )}
    </>
  );
}
