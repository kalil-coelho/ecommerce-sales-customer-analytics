"""Modelos simples usados pelos filtros da interface."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


def _identity_key(value: object) -> str:
    return " ".join(str(value).strip().split()).casefold()


@dataclass(frozen=True, slots=True)
class SellerIdentityEntry:
    """Identidade canônica e aliases observados para um vendedor."""

    token: str
    label: str
    seller_id: str | None
    seller_names: tuple[str, ...] = ()

    def matches(self, value: str) -> bool:
        """Verifica token, rótulo, ID ou nome sem diferenciar caixa."""

        key = _identity_key(value)
        candidates = {self.token.casefold(), _identity_key(self.label)}
        if self.seller_id is not None:
            candidates.add(_identity_key(self.seller_id))
        candidates.update(_identity_key(name) for name in self.seller_names)
        return key in candidates


@dataclass(frozen=True, slots=True)
class SellerIdentity:
    """Mapa imutável entre IDs, nomes e rótulos exibidos no filtro."""

    entries: tuple[SellerIdentityEntry, ...] = ()

    @property
    def labels(self) -> tuple[str, ...]:
        """Rótulos estáveis e amigáveis para a interface."""

        return tuple(entry.label for entry in self.entries)

    def canonical_tokens(self, values: tuple[str, ...]) -> tuple[str, ...]:
        """Converte rótulos ou aliases em tokens, preservando ambiguidades."""

        tokens: list[str] = []
        for value in values:
            matched = [entry.token for entry in self.entries if entry.matches(value)]
            if not matched and value.startswith(("id:", "name:")):
                matched = [value]
            for token in matched:
                if token not in tokens:
                    tokens.append(token)
        return tuple(tokens)

    def entries_for(self, values: tuple[str, ...]) -> tuple[SellerIdentityEntry, ...]:
        """Retorna identidades selecionadas por token, rótulo ou alias."""

        tokens = set(self.canonical_tokens(values))
        return tuple(entry for entry in self.entries if entry.token in tokens)


@dataclass(frozen=True, slots=True)
class GlobalFilters:
    """Seleções globais aplicáveis às relações que possuem a dimensão."""

    start_date: date | None = None
    end_date: date | None = None
    geography: tuple[str, ...] = ()
    states: tuple[str, ...] = ()
    regions: tuple[str, ...] = ()
    categories: tuple[str, ...] = ()
    subcategories: tuple[str, ...] = ()
    sellers: tuple[str, ...] = ()
    statuses: tuple[str, ...] = ()
    rfm_segments: tuple[str, ...] = ()
    payment_types: tuple[str, ...] = ()
    sales_channels: tuple[str, ...] = ()

    @property
    def has_selections(self) -> bool:
        """Indica se ao menos um filtro foi selecionado."""

        return any(
            (
                self.start_date,
                self.end_date,
                self.geography,
                self.states,
                self.regions,
                self.categories,
                self.subcategories,
                self.sellers,
                self.statuses,
                self.rfm_segments,
                self.payment_types,
                self.sales_channels,
            )
        )
