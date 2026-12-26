import { useEffect, useMemo, useRef, useState } from "react";
import {
  Accordion, AccordionButton, AccordionIcon, AccordionItem, AccordionPanel,
  Alert, AlertDescription, AlertDialog, AlertDialogBody, AlertDialogContent, AlertDialogFooter, AlertDialogHeader,
  AlertDialogOverlay, AlertIcon, Badge, Box, Button, Checkbox, Flex, FormControl, FormLabel, Input, Select,
  SimpleGrid, Spinner, Stack, Tag, Text, Textarea, Wrap, useDisclosure, useToast,
} from "@chakra-ui/react";
import { Carte, Panneau } from "../../composants/base.jsx";
import Icone from "../../composants/Icones.jsx";
import { envoyer, envoyerFormulaire, lire } from "../../api.js";
import { useFiltres, usePortee } from "../../filtres.jsx";
import { dateHeure } from "../../format.js";

export const HORS = "le profil ne dépend pas des filtres";
const QUALIFS = [["", "Non précisée"], ["employe", "Employé(e)"], ["technicien", "Technicien(ne), agent de maîtrise"], ["cadre", "Cadre"]];
const ORIGINES = { llm: ["Modèle", "purple"], local: ["Local", "gray"], utilisateur: ["Ajoutée", "green"] };

// Étape 1 : déposer un fichier ou coller son parcours, avec l'accord.
export function Depot({ llm, onFait, onAnnuler }) {
  const [fichier, setFichier] = useState(null);
  const [texte, setTexte] = useState("");
  const [accord, setAccord] = useState(false);
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState("");
  const champ = useRef(null);
  const envoyerCv = async (e) => {
    e.preventDefault();
    setErreur(""); setEnvoi(true);
    const d = new FormData();
    if (fichier) d.append("fichier", fichier);
    else d.append("texte", texte);
    d.append("consentement", accord ? "true" : "false");
    try {
      onFait(await envoyerFormulaire("/profil/cv", d));
    } catch (x) {
      setErreur(x.message);
    } finally {
      setEnvoi(false);
    }
  };
  return (
    <Panneau titre="Déposer votre CV" sousTitre="PDF ou Word (.docx), 5 Mo au plus. Vous n'avez pas de CV ? Collez votre parcours." icone="document" maxW="760px">
      <form onSubmit={envoyerCv} noValidate>
        {erreur && <Alert status="error" fontSize="sm" mb={4}><AlertIcon />{erreur}</Alert>}
        <Stack spacing={4}>
          <Flex direction={{ base: "column", md: "row" }} gap={3} align={{ md: "center" }}>
            <input ref={champ} type="file" accept=".pdf,.docx,.txt" hidden
              onChange={(e) => { setFichier(e.target.files?.[0] || null); setErreur(""); }} />
            <Button leftIcon={<Icone nom="document" taille={16} />} variant="outline" onClick={() => champ.current?.click()}>
              Choisir un fichier</Button>
            <Text fontSize="sm" color={fichier ? "texte" : "discret"} noOfLines={1}>
              {fichier ? fichier.name : "Aucun fichier choisi"}</Text>
            {fichier && <Button size="xs" variant="ghost" onClick={() => { setFichier(null); champ.current.value = ""; }}>Retirer</Button>}
          </Flex>
          {!fichier && (
            <FormControl>
              <FormLabel fontSize="sm">Ou collez votre parcours</FormLabel>
              <Textarea value={texte} onChange={(e) => setTexte(e.target.value)} rows={8} maxLength={60000}
                placeholder="Postes occupés, missions, formations, outils…" />
            </FormControl>
          )}
          <Checkbox isChecked={accord} onChange={(e) => setAccord(e.target.checked)} alignItems="flex-start">
            <Text fontSize="sm">J'accepte que TriVoie lise mon CV et l'enregistre dans mon compte. Je peux le supprimer
              à tout moment ; il est effacé avec mon compte.
              {llm ? " Le texte, sans nom ni contacts, est lu par un modèle de langage." : ""}</Text>
          </Checkbox>
          <Flex gap={3}>
            <Button type="submit" variant="brand" size="lg" isLoading={envoi} loadingText="Lecture du CV (moins d'une minute)…"
              isDisabled={!accord || (!fichier && texte.trim().length < 80)}>Analyser mon CV</Button>
            {onAnnuler && <Button variant="ghost" onClick={onAnnuler}>Annuler</Button>}
          </Flex>
          {!accord && <Text fontSize="xs" color="discret">Cochez l'accord pour lancer l'analyse.</Text>}
        </Stack>
      </form>
    </Panneau>
  );
}

function Competence({ c, garde, onBasculer }) {
  const [origine, couleur] = ORIGINES[c.origine] || ORIGINES.local;
  return (
    <Flex gap={3} py={2.5} borderBottomWidth="1px" borderColor="bordure" align="flex-start" opacity={garde ? 1 : 0.55}>
      <Checkbox isChecked={garde} onChange={onBasculer} mt={0.5} aria-label={`Garder ${c.libelle}`} />
      <Box flex="1" minW={0}>
        <Flex gap={2} align="center" wrap="wrap">
          <Text fontSize="sm" fontWeight="600" color="titre" textDecoration={garde ? "none" : "line-through"}>{c.libelle}</Text>
          {c.origine === "utilisateur" && <Badge colorScheme={couleur} variant="subtle" fontSize="10px">{origine}</Badge>}
        </Flex>
        {c.phrase && <Text fontSize="xs" color="discret" mt={0.5} fontStyle="italic" noOfLines={2}>« {c.phrase} »</Text>}
      </Box>
    </Flex>
  );
}

function Ajout({ dejaLa, onAjouter }) {
  const [q, setQ] = useState("");
  const [res, setRes] = useState([]);
  const [charge, setCharge] = useState(false);
  useEffect(() => {
    if (q.trim().length < 3) { setRes([]); return; }
    let actif = true;
    const t = setTimeout(() => {
      setCharge(true);
      lire("/competences/recherche", { q }).then((r) => actif && setRes(r)).catch(() => actif && setRes([]))
        .finally(() => actif && setCharge(false));
    }, 300);
    return () => { actif = false; clearTimeout(t); };
  }, [q]);
  return (
    <Box mt={4}>
      <FormLabel fontSize="sm">Ajouter une compétence du ROME</FormLabel>
      <Input size="sm" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ex. : facturation, recrutement, SQL…" />
      {charge && <Spinner size="sm" mt={2} color="accent" />}
      <Stack spacing={1} mt={2}>
        {res.filter((r) => !dejaLa.has(r.code_ogr)).slice(0, 8).map((r) => (
          <Flex key={r.code_ogr} align="center" justify="space-between" gap={2} fontSize="sm">
            <Text noOfLines={1}>{r.libelle}</Text>
            <Button size="xs" variant="outline" onClick={() => { onAjouter(r); setQ(""); }}>Ajouter</Button>
          </Flex>
        ))}
      </Stack>
    </Box>
  );
}

function Liste({ titre, elements, rendu }) {
  if (!elements?.length) return null;
  return (
    <Box>
      <Text fontSize="13px" fontWeight="600" color="discret" mb={1.5}>{titre}</Text>
      <Stack spacing={1.5}>{elements.map((e, i) => <Text key={i} fontSize="sm">{rendu(e)}</Text>)}</Stack>
    </Box>
  );
}

// Le CV enregistré : télécharger, remplacer, supprimer.
export function FichierCv({ profil, onRemplacer, onSupprime }) {
  const suppr = useDisclosure();
  const annuler = useRef(null);
  const supprimer = async () => {
    await envoyer("/profil/cv", undefined, "DELETE");
    suppr.onClose();
    onSupprime();
  };
  return (
    <Carte>
      <Flex justify="space-between" align={{ base: "flex-start", md: "center" }} gap={3} direction={{ base: "column", md: "row" }}>
        <Flex gap={3} align="center" minW={0}>
          <Icone nom="document" taille={22} />
          <Box minW={0}>
            <Text fontWeight="600" color="titre" noOfLines={1}>{profil.cv.nom_fichier}</Text>
            <Text fontSize="xs" color="discret">
              Déposé le {dateHeure(profil.cv.date_depot)} · {profil.competences.length} compétences trouvées
              {profil.cv.methode === "llm" ? " (lu par un modèle de langage)" : ""}</Text>
          </Box>
        </Flex>
        <Wrap spacing={2}>
          {profil.cv.fichier_disponible && <Button as="a" href="/api/profil/cv/fichier" size="sm" variant="ghost">Télécharger</Button>}
          <Button size="sm" variant="ghost" onClick={onRemplacer}>Remplacer</Button>
          <Button size="sm" variant="ghost" colorScheme="red" onClick={suppr.onOpen}>Supprimer</Button>
        </Wrap>
      </Flex>
      <AlertDialog isOpen={suppr.isOpen} leastDestructiveRef={annuler} onClose={suppr.onClose}>
        <AlertDialogOverlay>
          <AlertDialogContent>
            <AlertDialogHeader fontSize="md">Supprimer votre CV ?</AlertDialogHeader>
            <AlertDialogBody fontSize="sm">Le fichier, le texte lu et votre profil seront effacés. Cette action est définitive.</AlertDialogBody>
            <AlertDialogFooter gap={2}>
              <Button ref={annuler} variant="ghost" onClick={suppr.onClose}>Annuler</Button>
              <Button colorScheme="red" onClick={supprimer}>Supprimer</Button>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialogOverlay>
      </AlertDialog>
    </Carte>
  );
}

// Étape 2 : vérifier le profil détecté puis le valider.
export function Validation({ profil, onValide }) {
  const { refs } = useFiltres();
  const toast = useToast();
  const [actuel, setActuel] = useState(profil.code_rome_actuel || profil.metiers_detectes?.[0]?.code_rome || "");
  const [dep, setDep] = useState(profil.code_departement || "");
  const [qualif, setQualif] = useState(profil.qualification || "");
  const [gardes, setGardes] = useState(() => new Set(profil.competences.filter((c) => c.statut !== "retiree").map((c) => c.code_ogr)));
  const [ajouts, setAjouts] = useState([]);
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState("");

  const dejaLa = useMemo(() => new Set([...profil.competences.map((c) => c.code_ogr), ...ajouts.map((a) => a.code_ogr)]),
    [profil.competences, ajouts]);
  const detectes = new Set((profil.metiers_detectes || []).map((m) => m.code_rome));
  const nbGardes = gardes.size + ajouts.length;
  const luDansCv = profil.experiences?.length || profil.formations?.length || profil.mots_cles?.length;

  const basculer = (code) => setGardes((g) => { const n = new Set(g); n.has(code) ? n.delete(code) : n.add(code); return n; });
  const valider = async () => {
    setErreur(""); setEnvoi(true);
    const competences = Object.fromEntries(profil.competences.map((c) => [c.code_ogr, gardes.has(c.code_ogr) ? "confirmee" : "retiree"]));
    try {
      const p = await envoyer("/profil", { code_rome_actuel: actuel, competences, ajouts: ajouts.map((a) => a.code_ogr),
        code_departement: dep || null, qualification: qualif || null }, "PUT");
      toast({ status: "success", title: "Profil enregistré", duration: 2500 });
      await onValide(p);
    } catch (x) {
      setErreur(x.message);
    } finally {
      setEnvoi(false);
    }
  };

  return (
    <Stack spacing={4}>
      <Panneau titre="Votre situation" sousTitre="Vérifiez votre métier actuel : c'est le point de départ des trois voies." icone="utilisateur">
        <SimpleGrid columns={{ base: 1, md: 3 }} spacing={4}>
          <FormControl isRequired>
            <FormLabel fontSize="sm">Métier actuel</FormLabel>
            <Select size="sm" value={actuel} onChange={(e) => setActuel(e.target.value)} placeholder="Choisir…">
              {profil.metiers_detectes?.length > 0 && (
                <optgroup label="Trouvés dans votre CV">
                  {profil.metiers_detectes.map((m) => <option key={m.code_rome} value={m.code_rome}>{m.libelle}</option>)}
                </optgroup>
              )}
              <optgroup label="Tous les métiers">
                {(refs?.metiers || []).filter((m) => !detectes.has(m.code_rome)).map((m) =>
                  <option key={m.code_rome} value={m.code_rome}>{m.libelle}</option>)}
              </optgroup>
            </Select>
          </FormControl>
          <FormControl>
            <FormLabel fontSize="sm">Département (facultatif)</FormLabel>
            <Select size="sm" value={dep} onChange={(e) => setDep(e.target.value)} placeholder="France entière">
              {(refs?.departements || []).map((d) => <option key={d.code_departement} value={d.code_departement}>{d.code_departement} · {d.libelle}</option>)}
            </Select>
          </FormControl>
          <FormControl>
            <FormLabel fontSize="sm">Qualification (facultatif)</FormLabel>
            <Select size="sm" value={qualif} onChange={(e) => setQualif(e.target.value)}>
              {QUALIFS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </Select>
          </FormControl>
        </SimpleGrid>
      </Panneau>

      {profil.remarques?.length > 0 && (
        <Alert status="info" fontSize="sm" borderRadius="carte">
          <AlertIcon /><AlertDescription>{profil.remarques.join(" ")}</AlertDescription>
        </Alert>
      )}

      <Panneau titre={`Vos compétences (${nbGardes} gardées)`}
        sousTitre="Décochez ce qui ne vous correspond pas. La phrase de votre CV est rappelée sous chaque compétence." icone="etoile">
        {profil.competences.length === 0 && <Text fontSize="sm" color="discret">Aucune compétence reconnue. Ajoutez-en ci-dessous.</Text>}
        {profil.competences.map((c) => (
          <Competence key={c.code_ogr} c={c} garde={gardes.has(c.code_ogr)} onBasculer={() => basculer(c.code_ogr)} />
        ))}
        {ajouts.map((a) => (
          <Flex key={a.code_ogr} gap={3} py={2.5} borderBottomWidth="1px" borderColor="bordure" align="center">
            <Badge colorScheme="green" variant="subtle" fontSize="10px">Ajoutée</Badge>
            <Text fontSize="sm" fontWeight="600" flex="1">{a.libelle}</Text>
            <Button size="xs" variant="ghost" onClick={() => setAjouts((l) => l.filter((x) => x.code_ogr !== a.code_ogr))}>Retirer</Button>
          </Flex>
        ))}
        <Ajout dejaLa={dejaLa} onAjouter={(r) => setAjouts((l) => [...l, r])} />
      </Panneau>

      {luDansCv ? (
        <Accordion allowToggle>
          <AccordionItem borderWidth="1px" borderColor="bordure" borderRadius="carte" bg="surface">
            <AccordionButton py={3}>
              <Text flex="1" textAlign="left" fontSize="sm" fontWeight="600" color="titre">Ce que nous avons lu d'autre dans votre CV</Text>
              <AccordionIcon />
            </AccordionButton>
            <AccordionPanel>
              <SimpleGrid columns={{ base: 1, md: 3 }} spacing={4}>
                <Liste titre="Expériences" elements={profil.experiences}
                  rendu={(e) => [e.intitule, e.employeur, [e.debut, e.fin].filter(Boolean).join(" – ")].filter(Boolean).join(" · ")} />
                <Liste titre="Formations" elements={profil.formations}
                  rendu={(f) => [f.intitule, f.etablissement, f.annee].filter(Boolean).join(" · ")} />
                {profil.mots_cles?.length > 0 && (
                  <Box>
                    <Text fontSize="13px" fontWeight="600" color="discret" mb={1.5}>Outils, langues, certifications</Text>
                    <Wrap spacing={1.5}>{profil.mots_cles.map((m) => <Tag key={m.mot_cle} size="sm">{m.mot_cle}</Tag>)}</Wrap>
                  </Box>
                )}
              </SimpleGrid>
            </AccordionPanel>
          </AccordionItem>
        </Accordion>
      ) : null}

      {erreur && <Alert status="error" fontSize="sm"><AlertIcon />{erreur}</Alert>}
      <Flex justify="flex-end" align="center" gap={3} wrap="wrap" position="sticky" bottom={0} py={3} bg="fond" zIndex={5}>
        {(!actuel || nbGardes === 0) && <Text fontSize="sm" color="discret">
          {!actuel ? "Choisissez votre métier actuel." : "Gardez au moins une compétence."}</Text>}
        <Button variant="brand" size="lg" onClick={valider} isLoading={envoi} isDisabled={!actuel || nbGardes === 0}
          rightIcon={<Icone nom="fleche" taille={18} />}>Voir mes trois voies</Button>
      </Flex>
    </Stack>
  );
}
