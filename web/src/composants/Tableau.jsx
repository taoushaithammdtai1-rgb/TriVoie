import { useMemo, useState } from "react";
import {
  Box, Button, Flex, Input, InputGroup, InputLeftElement, Table, Tbody, Td, Text, Th, Thead, Tr,
} from "@chakra-ui/react";
import { nombre } from "../format.js";
import Icone from "./Icones.jsx";

const normaliser = (s) => String(s ?? "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

// Tableau avec tri par colonne, recherche et pagination.
// colonnes : [{ cle, titre, num?, rendu?(ligne), tri?(ligne) }]
export default function Tableau({
  colonnes, lignes, recherche = true, parPage = 15, triInitial, onLigne, placeholder = "Rechercher…",
  vide = "Aucune ligne.", hauteurMax, estSelection,
}) {
  const [q, setQ] = useState("");
  const [tri, setTri] = useState(triInitial || null); // { cle, sens: 1 | -1 }
  const [page, setPage] = useState(0);

  const filtrees = useMemo(() => {
    let l = lignes || [];
    if (q) {
      const n = normaliser(q);
      l = l.filter((x) => colonnes.some((c) => normaliser(c.texte ? c.texte(x) : x[c.cle]).includes(n)));
    }
    if (tri) {
      const col = colonnes.find((c) => c.cle === tri.cle);
      const v = (x) => (col?.tri ? col.tri(x) : x[tri.cle]);
      l = [...l].sort((a, b) => {
        const va = v(a), vb = v(b);
        if (va === null || va === undefined) return 1;
        if (vb === null || vb === undefined) return -1;
        return (typeof va === "number" ? va - vb : String(va).localeCompare(String(vb), "fr")) * tri.sens;
      });
    }
    return l;
  }, [lignes, q, tri, colonnes]);

  const pages = Math.max(1, Math.ceil(filtrees.length / parPage));
  const p = Math.min(page, pages - 1);
  const visibles = filtrees.slice(p * parPage, (p + 1) * parPage);

  const trier = (c) => {
    setPage(0);
    setTri((t) => (t?.cle === c.cle ? { cle: c.cle, sens: -t.sens } : { cle: c.cle, sens: c.num ? -1 : 1 }));
  };

  return (
    <Box minW={0}>
      {recherche && (
        <InputGroup mb={4} maxW="360px">
          <InputLeftElement pointerEvents="none" color="titre" h="40px"><Icone nom="recherche" taille={15} /></InputLeftElement>
          <Input variant="recherche" h="40px" value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }}
            placeholder={placeholder} fontSize="16px" aria-label={placeholder} />
        </InputGroup>
      )}
      <Box overflowX="auto" maxH={hauteurMax} overflowY={hauteurMax ? "auto" : undefined}>
        <Table size="sm" variant="simple">
          <Thead position={hauteurMax ? "sticky" : undefined} top={0} bg="surface" zIndex={1}>
            <Tr>
              {colonnes.map((c) => (
                <Th key={c.cle} isNumeric={c.num} cursor="pointer" userSelect="none" onClick={() => trier(c)}
                  color="discret" fontWeight="600" fontSize="11px" letterSpacing="0.05em" textTransform="uppercase" bg="surface2"
                  borderColor="bordure" py={3} px={3} whiteSpace="nowrap"
                  aria-sort={tri?.cle === c.cle ? (tri.sens > 0 ? "ascending" : "descending") : "none"}>
                  {c.titre}{tri?.cle === c.cle ? (tri.sens > 0 ? " ↑" : " ↓") : ""}
                </Th>
              ))}
            </Tr>
          </Thead>
          <Tbody>
            {visibles.map((x, i) => (
              <Tr key={i} onClick={onLigne ? () => onLigne(x) : undefined}
                cursor={onLigne ? "pointer" : undefined}
                bg={estSelection?.(x) ? "selectionFond" : undefined}
                boxShadow={estSelection?.(x) ? "inset 3px 0 0 var(--chakra-colors-selection)" : undefined}
                _hover={onLigne ? { bg: estSelection?.(x) ? "selectionFond" : "surface2" } : undefined}>
                {colonnes.map((c) => (
                  <Td key={c.cle} isNumeric={c.num} py={2.5} px={3} fontSize="sm" fontWeight={c.num ? "600" : "400"}
                    color="texte" borderColor="bordure" whiteSpace={c.num ? "nowrap" : undefined}>
                    {c.rendu ? c.rendu(x) : c.num ? nombre(x[c.cle]) : (x[c.cle] ?? "—")}
                  </Td>
                ))}
              </Tr>
            ))}
          </Tbody>
        </Table>
        {!visibles.length && <Text p={4} fontSize="sm" color="discret">{vide}</Text>}
      </Box>
      <Flex justify="space-between" align="center" mt={3} fontSize="sm" color="discret" gap={2} wrap="wrap">
        <Text>{nombre(filtrees.length)} ligne{filtrees.length > 1 ? "s" : ""}</Text>
        {pages > 1 && (
          <Flex gap={2} align="center">
            <Button size="sm" variant="light" onClick={() => setPage(p - 1)} isDisabled={p === 0}>Précédent</Button>
            <Text fontWeight="500">{p + 1} / {pages}</Text>
            <Button size="sm" variant="lightBrand" onClick={() => setPage(p + 1)} isDisabled={p >= pages - 1}>Suivant</Button>
          </Flex>
        )}
      </Flex>
    </Box>
  );
}
