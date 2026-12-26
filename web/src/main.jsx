import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { ChakraProvider, ColorModeScript } from "@chakra-ui/react";
import "@fontsource/overpass/400.css";
import "@fontsource/overpass/500.css";
import "@fontsource/overpass/600.css";
import "@fontsource/overpass/700.css";
import "@fontsource/overpass/800.css";
import theme from "./theme.js";
import App from "./App.jsx";
import { FiltresProvider } from "./filtres.jsx";
import { CompteProvider } from "./compte.jsx";

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <ColorModeScript initialColorMode={theme.config.initialColorMode} />
    <ChakraProvider theme={theme}>
      <BrowserRouter>
        <CompteProvider>
          <FiltresProvider>
            <App />
          </FiltresProvider>
        </CompteProvider>
      </BrowserRouter>
    </ChakraProvider>
  </React.StrictMode>
);
