"""Tests for stored generated tickets."""

from __future__ import annotations

from lottery_intelligence.database.repositories import DrawRepository, TicketRecord


def test_save_and_list_tickets(repository: DrawRepository) -> None:
    saved = repository.save_tickets(
        [
            TicketRecord(
                lottery="mega-sena", strategy="random", numbers=(1, 2, 3, 4, 5, 6), seed=7
            ),
            TicketRecord(lottery="mega-sena", strategy="sum", numbers=(10, 20, 30, 40, 50, 60)),
        ]
    )

    assert saved == 2
    tickets = repository.list_tickets("mega-sena")
    assert len(tickets) == 2
    assert tickets[0].strategy == "sum", "newest first"
    assert tickets[0].numbers == (10, 20, 30, 40, 50, 60)
    assert tickets[1].seed == 7
    assert tickets[0].id is not None


def test_tickets_are_scoped_by_lottery(repository: DrawRepository) -> None:
    repository.save_tickets(
        [
            TicketRecord(lottery="mega-sena", strategy="random", numbers=(1, 2, 3, 4, 5, 6)),
            TicketRecord(lottery="quina", strategy="random", numbers=(1, 2, 3, 4, 5)),
        ]
    )

    assert len(repository.list_tickets("mega-sena")) == 1
    assert len(repository.list_tickets("quina")) == 1
    assert repository.list_tickets("lotofacil") == []


def test_list_tickets_respects_limit(repository: DrawRepository) -> None:
    repository.save_tickets(
        [
            TicketRecord(
                lottery="quina",
                strategy="random",
                numbers=(number, number + 1, number + 2, number + 3, number + 4),
            )
            for number in range(1, 11)
        ]
    )
    assert len(repository.list_tickets("quina", limit=3)) == 3


def test_saving_nothing_is_a_no_op(repository: DrawRepository) -> None:
    assert repository.save_tickets([]) == 0
    assert repository.list_tickets("mega-sena") == []
