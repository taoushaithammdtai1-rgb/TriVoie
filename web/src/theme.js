import { extendTheme } from "@chakra-ui/react";
import { mode } from "@chakra-ui/theme-tools";

// Charte TriVoie : la signalétique routière. Une voie = une couleur, comme sur un panneau.
// Bleu #1F7FBF (rester, couleur du rapport), vert (évoluer), ambre (se reconvertir).
// Marine pour la structure, turquoise pour la sélection d'un filtre.
// Police Overpass (dérivée des panneaux routiers), chiffres tabulaires. Cartes plates, arrondi 6 px.
export const COULEURS = {
  bleu: "#1F7FBF", marine: "#0B2545", turquoise: "#0FA3A3", ambre: "#E0962A",
  rouge: "#C8424F", vert: "#2A8A5C", ardoise: "#5B6B7F", fond: "#EDF0F3",
};
// Couleur de chaque voie, partout dans l'interface.
export const VOIES = { rester: "#1F7FBF", evoluer: "#2A8A5C", reconvertir: "#D98A1C" };
export const OMBRE = "none";
export const OMBRE_HAUTE = "0 8px 24px rgba(11, 37, 69, 0.12)";

const theme = extendTheme({
  config: { initialColorMode: "light", useSystemColorMode: false },
  fonts: {
    heading: "'Overpass', system-ui, sans-serif",
    body: "'Overpass', system-ui, sans-serif",
  },
  colors: {
    // brand = bleu TriVoie (garde le nom « brand » pour colorScheme).
    brand: {
      50: "#EAF4FB", 100: "#CFE5F5", 200: "#A3CDEC", 300: "#6FB1DE", 400: "#3F95CF",
      500: "#1F7FBF", 600: "#18699F", 700: "#12537F", 800: "#0D3D5F", 900: "#082841",
    },
    marine: {
      50: "#E8EDF3", 100: "#C9D4E2", 200: "#9AAEC6", 300: "#6A86A8", 400: "#3E6089",
      500: "#1D426D", 600: "#134074", 700: "#0F3359", 800: "#0B2545", 900: "#071A31", 950: "#050F1E",
    },
    turquoise: { 50: "#E6F7F7", 100: "#C2ECEC", 300: "#5CCACA", 400: "#2DB6B6", 500: "#0FA3A3", 600: "#0B8585", 700: "#086868" },
    ardoise: { 50: "#F3F5F8", 100: "#E6EAF0", 200: "#D5DCE5", 300: "#B4BFCC", 400: "#8795A6", 500: "#5B6B7F", 600: "#46546A", 700: "#323E50", 800: "#1F2937", 900: "#14263B" },
    red: { 50: "#FBECEE", 100: "#F5D0D4", 400: "#DC6873", 500: "#C8424F", 600: "#A8323E" },
    orange: { 50: "#FDF3E3", 100: "#F9E0B9", 400: "#E8AC52", 500: "#E0962A", 600: "#B9761A" },
    green: { 50: "#E8F5EE", 100: "#C5E6D4", 400: "#4DAE82", 500: "#2A8A5C", 600: "#21704A" },
    voie: { rester: "#1F7FBF", evoluer: "#2A8A5C", reconvertir: "#D98A1C" },
  },
  semanticTokens: {
    colors: {
      fond: { default: "#EDF0F3", _dark: "marine.950" },
      surface: { default: "white", _dark: "marine.900" },
      surface2: { default: "ardoise.50", _dark: "marine.800" },
      bordure: { default: "ardoise.200", _dark: "whiteAlpha.200" },
      discret: { default: "ardoise.500", _dark: "ardoise.300" },
      texte: { default: "ardoise.900", _dark: "ardoise.50" },
      titre: { default: "marine.800", _dark: "white" },
      accent: { default: "brand.500", _dark: "brand.300" },
      selection: { default: "turquoise.500", _dark: "turquoise.400" },
      selectionFond: { default: "turquoise.50", _dark: "rgba(15, 163, 163, 0.16)" },
    },
  },
  shadows: { carte: OMBRE, haute: OMBRE_HAUTE, outline: "0 0 0 3px rgba(31, 127, 191, 0.35)" },
  radii: { carte: "6px", panneau: "10px" },
  styles: {
    global: (p) => ({
      body: {
        bg: mode("#EDF0F3", "marine.950")(p), color: mode("ardoise.900", "ardoise.50")(p),
        fontFeatureSettings: "'tnum' on, 'lnum' on",
      },
      "h1, h2, h3": { letterSpacing: "-0.015em" },
      ":focus-visible": { outline: "2px solid #1F7FBF", outlineOffset: "2px" },
      "@media (prefers-reduced-motion: reduce)": { "*, *::before, *::after": { transition: "none !important", animation: "none !important" } },
      "::selection": { bg: "brand.100" },
    }),
  },
  components: {
    Button: {
      baseStyle: { borderRadius: "6px", fontWeight: "700" },
      variants: {
        brand: (p) => ({
          bg: mode("brand.500", "brand.400")(p), color: "white",
          _hover: { bg: mode("brand.600", "brand.300")(p), _disabled: { bg: "brand.500" } },
          _active: { bg: mode("brand.700", "brand.300")(p) },
        }),
        light: (p) => ({
          bg: mode("ardoise.50", "whiteAlpha.100")(p), color: mode("ardoise.700", "white")(p),
          borderWidth: "1px", borderColor: mode("ardoise.100", "whiteAlpha.100")(p),
          _hover: { bg: mode("ardoise.100", "whiteAlpha.200")(p) },
        }),
        lightBrand: (p) => ({
          bg: mode("brand.50", "whiteAlpha.100")(p), color: mode("brand.600", "brand.200")(p),
          _hover: { bg: mode("brand.100", "whiteAlpha.200")(p) },
        }),
      },
    },
    Select: {
      variants: {
        pilule: (p) => ({
          field: {
            bg: mode("white", "marine.900")(p), color: mode("ardoise.900", "white")(p),
            borderWidth: "1px", borderColor: mode("ardoise.200", "whiteAlpha.200")(p),
            borderRadius: "6px", fontWeight: "500", fontSize: "sm", h: "38px",
            _hover: { borderColor: mode("ardoise.300", "whiteAlpha.300")(p) },
            _focusVisible: { borderColor: "brand.500", boxShadow: "0 0 0 1px #1F7FBF" },
          },
          icon: { color: "ardoise.400" },
        }),
      },
      defaultProps: { variant: "pilule" },
    },
    Input: {
      variants: {
        pilule: (p) => ({
          field: {
            bg: mode("white", "marine.900")(p), color: mode("ardoise.900", "white")(p),
            borderWidth: "1px", borderColor: mode("ardoise.200", "whiteAlpha.200")(p),
            borderRadius: "6px", fontWeight: "500", h: "38px",
            _placeholder: { color: "ardoise.400", fontWeight: "400" },
            _hover: { borderColor: mode("ardoise.300", "whiteAlpha.300")(p) },
            _focusVisible: { borderColor: "brand.500", boxShadow: "0 0 0 1px #1F7FBF" },
          },
        }),
        recherche: (p) => ({
          field: {
            bg: mode("ardoise.50", "marine.800")(p), color: mode("ardoise.900", "white")(p),
            borderWidth: "1px", borderColor: mode("ardoise.100", "whiteAlpha.100")(p),
            borderRadius: "8px", fontWeight: "500",
            _placeholder: { color: "ardoise.400", fontWeight: "400" },
            _focusVisible: { borderColor: "brand.500", bg: mode("white", "marine.900")(p) },
          },
        }),
      },
      defaultProps: { variant: "pilule" },
    },
    FormLabel: {
      baseStyle: { color: "discret", fontSize: "13px", fontWeight: "600", mb: 1 },
    },
    Tabs: {
      variants: {
        // Onglets soulignés, style rapport : trait bleu sous l'onglet actif.
        trivoie: (p) => ({
          tablist: { gap: 6, borderBottom: "1px solid", borderColor: mode("ardoise.100", "whiteAlpha.100")(p) },
          tab: {
            fontWeight: "600", fontSize: "sm", px: 0, py: 3, mb: "-1px",
            color: "ardoise.500", borderBottom: "2px solid transparent",
            _selected: { color: mode("marine.800", "white")(p), borderColor: "brand.500" },
            _hover: { color: mode("marine.800", "white")(p) },
          },
          tabpanel: { px: 0, pt: 5 },
        }),
      },
      defaultProps: { variant: "trivoie", colorScheme: "brand" },
    },
    Badge: { baseStyle: { borderRadius: "4px", px: 1.5, py: 0.5, fontWeight: "600", textTransform: "none", fontSize: "11px" } },
    Tag: { baseStyle: { container: { borderRadius: "6px", fontWeight: "500" } } },
    Tooltip: {
      baseStyle: (p) => ({
        bg: mode("marine.800", "white")(p), color: mode("white", "marine.800")(p),
        borderRadius: "6px", px: 2.5, py: 1.5, fontSize: "xs", fontWeight: "500",
      }),
    },
    Alert: { baseStyle: { container: { borderRadius: "6px" } } },
    Table: { baseStyle: { th: { fontFamily: "body" } } },
  },
});

export default theme;
