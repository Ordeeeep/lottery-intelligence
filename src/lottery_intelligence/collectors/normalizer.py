"""Convert source payloads into validated :class:`~lottery_intelligence.domain.draw.Draw` objects.

Normalization is deterministic and total: the same payload always produces the
same draws, or a :class:`ParseError` explaining exactly which field was wrong.
No silent defaults -- a lottery result is either fully parsed and validated, or
it is rejected.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any

from ..domain.draw import Draw
from ..domain.spec import ExtraFieldKind, LotterySpec
from ..exceptions import ParseError

#: Date format used by the Caixa API (``dd/mm/yyyy``).
DATE_FORMAT = "%d/%m/%Y"

#: The Caixa API reuses one field for both Time do Coração and Mês da Sorte.
CAIXA_EXTRA_FIELD = "nomeTimeCoracaoMesSorte"

_CAIXA_EXTRA_FIELDS: dict[ExtraFieldKind, tuple[str, ...]] = {
    ExtraFieldKind.TEAM: (CAIXA_EXTRA_FIELD,),
    ExtraFieldKind.MONTH: (CAIXA_EXTRA_FIELD,),
    ExtraFieldKind.OTHER: (CAIXA_EXTRA_FIELD,),
}

_MIRROR_EXTRA_FIELDS: dict[ExtraFieldKind, tuple[str, ...]] = {
    ExtraFieldKind.TEAM: ("timeCoracao",),
    ExtraFieldKind.MONTH: ("mesSorte",),
}


def normalize_caixa(
    spec: LotterySpec,
    payload: Mapping[str, Any],
    *,
    source_url: str,
    collected_at: datetime | None = None,
    provider: str = "caixa",
) -> list[Draw]:
    """Normalize a Caixa API payload (one contest, one or two draws)."""
    contest = _parse_contest(payload, spec=spec)
    draw_date = _parse_date(payload.get("dataApuracao"), spec=spec, contest=contest)
    number_lists = [
        _parse_numbers(
            payload.get("listaDezenas"), spec=spec, contest=contest, field="listaDezenas"
        )
    ]
    if spec.draws_per_contest > 1:
        if spec.draws_per_contest > 2:
            raise ParseError(
                f"{spec.slug}: payload layout for {spec.draws_per_contest} draws is not supported",
                context={"lottery": spec.slug, "contest": contest},
            )
        number_lists.append(
            _parse_numbers(
                payload.get("listaDezenasSegundoSorteio"),
                spec=spec,
                contest=contest,
                field="listaDezenasSegundoSorteio",
            )
        )
    return _build_draws(
        spec,
        contest=contest,
        draw_date=draw_date,
        number_lists=number_lists,
        extras=_extras(spec, payload, _CAIXA_EXTRA_FIELDS, contest=contest),
        provider=provider,
        source_url=source_url,
        collected_at=collected_at,
    )


def normalize_mirror(
    spec: LotterySpec,
    payload: Mapping[str, Any],
    *,
    source_url: str,
    collected_at: datetime | None = None,
    provider: str = "loteriascaixa-api",
) -> list[Draw]:
    """Normalize a community-mirror payload (used for Super Sete)."""
    contest = _parse_contest(payload, spec=spec, field="concurso")
    draw_date = _parse_date(payload.get("data"), spec=spec, contest=contest)
    numbers = _parse_numbers(payload.get("dezenas"), spec=spec, contest=contest, field="dezenas")
    number_lists = [numbers]
    return _build_draws(
        spec,
        contest=contest,
        draw_date=draw_date,
        number_lists=number_lists,
        extras=_extras(spec, payload, _MIRROR_EXTRA_FIELDS, contest=contest),
        provider=provider,
        source_url=source_url,
        collected_at=collected_at,
    )


# --------------------------------------------------------------------- helpers


def _parse_contest(payload: Mapping[str, Any], *, spec: LotterySpec, field: str = "numero") -> int:
    value = payload.get(field)
    try:
        contest = int(str(value).strip())
    except (TypeError, ValueError) as error:
        raise ParseError(
            f"{spec.slug}: invalid {field!r} in payload",
            context={"lottery": spec.slug, "field": field, "value": value},
        ) from error
    if contest < 1:
        raise ParseError(
            f"{spec.slug}: contest number must be positive",
            context={"lottery": spec.slug, "contest": contest},
        )
    return contest


def _parse_date(value: Any, *, spec: LotterySpec, contest: int) -> date:
    text = "" if value is None else str(value).strip()
    try:
        return datetime.strptime(text, DATE_FORMAT).date()
    except ValueError as error:
        raise ParseError(
            f"{spec.slug}: invalid draw date {text!r} for contest {contest}",
            context={"lottery": spec.slug, "contest": contest, "value": text},
        ) from error


def _parse_numbers(value: Any, *, spec: LotterySpec, contest: int, field: str) -> tuple[int, ...]:
    if not isinstance(value, Sequence) or isinstance(value, str | bytes) or not value:
        raise ParseError(
            f"{spec.slug}: missing numbers in {field!r} for contest {contest}",
            context={"lottery": spec.slug, "contest": contest, "field": field},
        )
    try:
        return tuple(int(str(item).strip()) for item in value)
    except (TypeError, ValueError) as error:
        raise ParseError(
            f"{spec.slug}: non-numeric entry in {field!r} for contest {contest}",
            context={
                "lottery": spec.slug,
                "contest": contest,
                "field": field,
                "value": list(value),
            },
        ) from error


def _text(value: Any) -> str:
    """Collapse NUL padding and repeated spaces ("GUARANI      /SP" -> "GUARANI /SP")."""
    if value is None:
        return ""
    return " ".join(str(value).replace("\x00", " ").split())


def _extras(
    spec: LotterySpec,
    payload: Mapping[str, Any],
    fields: Mapping[ExtraFieldKind, tuple[str, ...]],
    *,
    contest: int,
) -> dict[str, str]:
    if not spec.extras:
        return {}
    resolved: dict[str, str] = {}
    for extra in spec.extras:
        candidates = fields.get(extra.kind, (extra.key,))
        value = next(
            (text for text in (_text(payload.get(field)) for field in candidates) if text),
            "",
        )
        if not value:
            raise ParseError(
                f"{spec.slug}: missing extra field {extra.key!r} for contest {contest}",
                context={"lottery": spec.slug, "contest": contest, "field": extra.key},
            )
        resolved[extra.key] = value.title() if extra.kind is ExtraFieldKind.MONTH else value
    return resolved


def _build_draws(
    spec: LotterySpec,
    *,
    contest: int,
    draw_date: date,
    number_lists: Sequence[Sequence[int]],
    extras: Mapping[str, str],
    provider: str,
    source_url: str,
    collected_at: datetime | None,
) -> list[Draw]:
    if len(number_lists) != spec.draws_per_contest:
        raise ParseError(
            f"{spec.slug}: expected {spec.draws_per_contest} draw(s) per contest, "
            f"got {len(number_lists)}",
            context={"lottery": spec.slug, "contest": contest},
        )
    draws: list[Draw] = []
    for index, numbers in enumerate(number_lists):
        draw = Draw(
            lottery=spec.slug,
            contest=contest,
            draw_index=index,
            draw_date=draw_date,
            numbers=tuple(numbers),
            extras=dict(extras),
            source=provider,
            source_url=source_url,
            collected_at=collected_at,
        )
        draws.append(draw.validate_against(spec))
    return draws


__all__ = ["DATE_FORMAT", "normalize_caixa", "normalize_mirror"]
