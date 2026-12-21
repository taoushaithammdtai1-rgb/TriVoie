import { useEffect, useMemo, useRef, useState } from "react";
import {
  Box, Button, Flex, FormControl, FormLabel, IconButton, Input, InputGroup, InputLeftElement, InputRightElement,
  Select, Text, Tooltip, useColorMode,
} from "@chakra-ui/react";
import { NOMS, useFiltres, usePorteeActuelle } from "../filtres.jsx";
import Icone from "./Icones.jsx";

const normaliser = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

// Champ « métier » avec suggestions (1 923 métiers), au clavier : flèches, Entrée, Échap.
export function ChoixMetier({ metiers, valeur, onChoix, id = "filtre-metier", placeholder = "Nom ou code ROME", largeur = "260px", estompe }) {
  const actuel = metiers.find((m) => m.code_rome === valeur);
  const [saisie, setSaisie] = useState("");
  const [ouvert, setOuvert] = useState(false);
  const [actif, setActif] = useState(0);
  const boite = useRef(null);
  useEffect(() => { setSaisie(""); }, [valeur]);

  const resultats = useMemo(() => {
    const n = normaliser(saisie.trim());
    const liste = n
      ? metiers.filter((m) => normaliser(m.libelle).includes(n) || m.code_rome.toLowerCase().startsWith(n))
      : metiers.filter((m) => m.pilote);
    return liste.slice(0, 40);
  }, [saisie, metiers]);

  useEffect(() => {
    const fermer = (e) => boite.current && !boite.current.contains(e.target) && setOuvert(false);
    document.addEventListener("mousedown", fermer);
    return () => document.removeEventListener("mousedown", fermer);
  }, []);

  const choisir = (m) => { onChoix(m.code_rome); setOuvert(false); setSaisie(""); };
  const clavier = (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); setOuvert(true); setActif((a) => Math.min(a + 1, resultats.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActif((a) => Math.max(a - 1, 0)); }
    else if (e.key === "Enter" && ouvert && resultats[actif]) { e.preventDefault(); choisir(resultats[actif]); }
    else if (e.key === "Escape") setOuvert(false);
  };

  return (
    <Box ref={boite} position="relative" w={{ base: "100%", md: largeur }} opacity={estompe ? 0.55 : 1}>
      <InputGroup size="sm">
        <InputLeftElement pointerEvents="none" color="discret" h="38px"><Icone nom="recherche" taille={15} /></InputLeftElement>
        <Input id={id} h="38px" fontSize="sm" role="combobox" aria-expanded={ouvert} aria-controls={`${id}-liste`}
          aria-autocomplete="list" autoComplete="off"
          aria-activedescendant={ouvert && resultats[actif] ? `${id}-${resultats[actif].code_rome}` : undefined}
          value={ouvert ? saisie : saisie || (actuel ? actuel.libelle : "")}
          placeholder={placeholder}
          onFocus={() => { setOuvert(true); setActif(0); }}
          onChange={(e) => { setSaisie(e.target.value); setOuvert(true); setActif(0); }}
          onKeyDown={clavier} pr={valeur ? "32px" : undefined}
          borderColor={valeur ? "selection" : undefined} />
        {valeur && (
          <InputRightElement h="38px">
            <IconButton size="xs" variant="ghost" aria-label="Retirer le métier" icon={<Icone nom="croix" taille={14} />}
              onClick={() => onChoix("")} />
          </InputRightElement>
        )}
      </InputGroup>
      {ouvert && (
        <Box id={`${id}-liste`} role="listbox" position="absolute" zIndex={30} top="42px" left={0}
          w={{ base: "100%", md: "380px" }} maxH="340px" overflowY="auto" bg="surface" borderWidth="1px"
          borderColor="bordure" borderRadius="8px" boxShadow="haute" py={1}>
          {!saisie.trim() && <Text px={3} py={1.5} fontSize="11px" fontWeight="600" color="discret" textTransform="uppercase" letterSpacing="0.05em">
            Métiers pilotes · tapez pour chercher parmi {metiers.length.toLocaleString("fr-FR")}</Text>}
          {resultats.map((m, i) => (
            <Flex key={m.code_rome} id={`${id}-${m.code_rome}`} role="option" aria-selected={i === actif}
              px={3} py={2} gap={2} align="baseline" cursor="pointer" fontSize="sm"
              bg={i === actif ? "surface2" : undefined} onMouseEnter={() => setActif(i)}
              onMouseDown={(e) => { e.preventDefault(); choisir(m); }}>
              <Text fontSize="xs" color="discret" fontFamily="mono" flexShrink={0}>{m.code_rome}</Text>
              <Text flex="1" color="texte" noOfLines={1}>{m.libelle}</Text>
              {m.code_fap && <Text fontSize="xs" color="selection" flexShrink={0}>{m.code_fap}</Text>}
            </Flex>
          ))}
          {!resultats.length && <Text px={3} py={2} fontSize="sm" color="discret">Aucun métier ne correspond.</Text>}
        </Box>
      )}
    </Box>
  );
}

// Champ de filtre : estompé quand le filtre n'a pas d'effet sur la page, avec la raison au survol.
function Champ({ cle, portee, children, largeur }) {
  const effet = portee[cle];
  const raison = effet === true || effet === undefined ? null : effet;
  return (
    <Tooltip label={raison ? `Sans effet sur cette page : ${raison}` : null} hasArrow isDisabled={!raison} placement="bottom">
      <FormControl w={{ base: "100%", md: largeur }} flexShrink={0}>
        <FormLabel htmlFor={`filtre-${cle}`} display="flex" alignItems="center" gap={1}>
          {NOMS[cle]}{raison && <Icone nom="info" taille={12} />}
        </FormLabel>
        <Box opacity={raison ? 0.55 : 1}>{children}</Box>
      </FormControl>
    </Tooltip>
  );
}

// Barre des filtres communs, en haut de chaque page, et les filtres actifs en puces.
export default function BarreFiltres({ onMenu }) {
  const F = useFiltres();
  const portee = usePorteeActuelle();
  const { colorMode, toggleColorMode } = useColorMode();
  const sombre = colorMode === "dark";
  const r = F.refs;

  const domaines = useMemo(() => {
    if (!r) return [];
    const d22 = r.faps.filter((f) => f.niveau === 22);
    return d22.map((d) => ({ ...d, familles: r.faps.filter((f) => f.niveau === 228 && f.code_domaine === d.code_fap) }));
  }, [r]);
  const deps = r ? r.departements.filter((d) => !F.region || d.code_region === F.region) : [];

  return (
    <Box as="header" position="sticky" top={0} zIndex={20} bg="surface" borderBottomWidth="1px" borderColor="bordure"
      px={{ base: 4, md: 6 }} py={3} boxShadow="carte">
      <Flex gap={3} align="flex-end" wrap={{ base: "wrap", md: "wrap", "2xl": "nowrap" }}>
        <IconButton display={{ base: "inline-flex", xl: "none" }} aria-label="Ouvrir le menu" variant="light"
          icon={<Icone nom="menu" />} onClick={onMenu} alignSelf="flex-end" />
        <Flex align="center" gap={2} color="discret" alignSelf="flex-end" h="38px" display={{ base: "none", md: "flex" }}>
          <Icone nom="filtre" taille={16} />
          <Text fontSize="sm" fontWeight="600" color="titre">Filtres</Text>
        </Flex>
        {r ? (
          <>
            <Champ cle="region" portee={portee} largeur="190px">
              <Select id="filtre-region" size="sm" value={F.region} onChange={(e) => F.regler({ region: e.target.value })}
                borderColor={F.region ? "selection" : undefined}>
                <option value="">France entière</option>
                {r.regions.map((x) => <option key={x.code_region} value={x.code_region}>{x.libelle}</option>)}
              </Select>
            </Champ>
            <Champ cle="dep" portee={portee} largeur="200px">
              <Select id="filtre-dep" size="sm" value={F.dep} onChange={(e) => F.regler({ dep: e.target.value })}
                borderColor={F.dep ? "selection" : undefined}>
                <option value="">{F.region ? "Toute la région" : "Tous"}</option>
                {deps.map((d) => <option key={d.code_departement} value={d.code_departement}>{d.code_departement} · {d.libelle}</option>)}
              </Select>
            </Champ>
            <Champ cle="fap" portee={portee} largeur="240px">
              <Select id="filtre-fap" size="sm" value={F.fap} onChange={(e) => F.regler({ fap: e.target.value })}
                borderColor={F.fap ? "selection" : undefined}>
                <option value="">Toutes les familles</option>
                {domaines.map((d) => (
                  <optgroup key={d.code_fap} label={`${d.code_fap} · ${d.libelle}`}>
                    <option value={d.code_fap}>{d.code_fap} · tout le domaine</option>
                    {d.familles.map((f) => <option key={f.code_fap} value={f.code_fap}>{f.code_fap} · {f.libelle}</option>)}
                  </optgroup>
                ))}
              </Select>
            </Champ>
            <Champ cle="metier" portee={portee} largeur="260px">
              <ChoixMetier metiers={r.metiers} valeur={F.metier} onChoix={(c) => F.regler({ metier: c })} />
            </Champ>
          </>
        ) : (
          <Text fontSize="sm" color="discret" h="38px" display="flex" alignItems="center">
            {F.erreurRefs ? "Filtres indisponibles (API arrêtée ?)" : "Chargement des filtres…"}</Text>
        )}
        <Box flex="1" />
        <Tooltip label={sombre ? "Mode clair" : "Mode sombre"}>
          <IconButton variant="light" onClick={toggleColorMode} alignSelf="flex-end"
            aria-label={sombre ? "Passer en mode clair" : "Passer en mode sombre"}
            icon={<Icone nom={sombre ? "soleil" : "lune"} taille={17} />} />
        </Tooltip>
      </Flex>
      {F.actifs.length > 0 && (
        <Flex mt={3} gap={2} align="center" wrap="wrap">
          <Text fontSize="xs" color="discret" fontWeight="600">Filtres actifs :</Text>
          {F.actifs.map((k) => {
            const effet = portee[k];
            const sansEffet = effet !== true && effet !== undefined;
            return (
              <Tooltip key={k} label={sansEffet ? `Sans effet sur cette page : ${effet}` : null} isDisabled={!sansEffet} hasArrow>
                <Flex align="center" gap={1} pl={2.5} pr={1} h="26px" borderRadius="full" fontSize="xs"
                  bg={sansEffet ? "surface2" : "selectionFond"} color={sansEffet ? "discret" : "selection"}
                  borderWidth="1px" borderColor={sansEffet ? "bordure" : "selection"} borderStyle={sansEffet ? "dashed" : "solid"}>
                  <Text fontWeight="500" color="discret">{NOMS[k]} :</Text>
                  <Text fontWeight="700" noOfLines={1} maxW="280px">{F.libelle(k)}</Text>
                  <IconButton size="xs" variant="ghost" minW="20px" h="20px" borderRadius="full" color="inherit"
                    aria-label={`Retirer le filtre ${NOMS[k]}`} icon={<Icone nom="croix" taille={12} />} onClick={() => F.retirer(k)} />
                </Flex>
              </Tooltip>
            );
          })}
          <Button size="xs" variant="ghost" color="discret" onClick={F.effacer}>Tout effacer</Button>
        </Flex>
      )}
    </Box>
  );
}
