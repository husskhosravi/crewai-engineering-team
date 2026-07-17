from __future__ import annotations

import pytest

from account_manager import (
    AccountError,
    AccountManager,
    AccountNotFoundError,
    InsufficientFundsError,
    InsufficientHoldingsError,
    InvalidTransactionError,
    transaction_to_dict,
)


class PriceProvider:
    def __init__(self) -> None:
        self.prices = {"AAPL": 100.0, "TSLA": 200.0, "GOOGL": 150.0}

    def __call__(self, symbol: str) -> float:
        if symbol not in self.prices:
            raise ValueError(f"Unknown symbol: {symbol}")
        return self.prices[symbol]


def fixed_price_provider(symbol: str) -> float:
    return PriceProvider()(symbol)


def make_manager() -> AccountManager:
    return AccountManager(price_provider=fixed_price_provider)


def test_create_account() -> None:
    manager = make_manager()
    account = manager.create_account("acct1", "Alice")
    assert account.account_id == "acct1"
    assert account.owner_name == "Alice"
    assert account.cash_balance == 0.0
    assert account.initial_deposit_total == 0.0
    assert account.holdings == {}
    assert len(account.transactions) == 0


def test_create_account_with_initial_deposit() -> None:
    manager = make_manager()
    account = manager.create_account("acct1", "Alice", 500.0)
    assert account.cash_balance == 500.0
    assert account.initial_deposit_total == 500.0
    assert len(account.transactions) == 1
    tx = account.transactions[0]
    assert tx.type == "deposit"
    assert tx.cash_amount == 500.0
    assert tx.total_value == 500.0


def test_duplicate_account_rejected() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice")
    with pytest.raises(AccountError):
        manager.create_account("acct1", "Bob")


def test_negative_initial_deposit_rejected() -> None:
    manager = make_manager()
    with pytest.raises(InvalidTransactionError):
        manager.create_account("acct1", "Alice", -1.0)


def test_deposit_increases_cash() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice")
    tx = manager.deposit("acct1", 250.0)
    account = manager.get_account("acct1")
    assert account.cash_balance == 250.0
    assert account.initial_deposit_total == 250.0
    assert tx.type == "deposit"


def test_withdraw_decreases_cash() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 500.0)
    manager.withdraw("acct1", 200.0)
    account = manager.get_account("acct1")
    assert account.cash_balance == 300.0
    assert account.initial_deposit_total == 500.0


def test_withdraw_rejects_insufficient_funds() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 100.0)
    with pytest.raises(InsufficientFundsError):
        manager.withdraw("acct1", 200.0)


def test_zero_or_negative_deposit_rejected() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice")
    with pytest.raises(InvalidTransactionError):
        manager.deposit("acct1", 0)
    with pytest.raises(InvalidTransactionError):
        manager.deposit("acct1", -10)


def test_zero_or_negative_withdrawal_rejected() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 100.0)
    with pytest.raises(InvalidTransactionError):
        manager.withdraw("acct1", 0)
    with pytest.raises(InvalidTransactionError):
        manager.withdraw("acct1", -10)


def test_buy_shares_updates_holdings_and_cash() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    tx = manager.buy_shares("acct1", "AAPL", 3)
    account = manager.get_account("acct1")
    assert account.cash_balance == 700.0
    assert account.holdings == {"AAPL": 3}
    assert tx.type == "buy"
    assert tx.symbol == "AAPL"
    assert tx.quantity == 3
    assert tx.share_price == 100.0
    assert tx.total_value == 300.0


def test_buy_shares_rejects_insufficient_funds() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 100.0)
    with pytest.raises(InsufficientFundsError):
        manager.buy_shares("acct1", "TSLA", 1)


def test_buy_shares_invalid_quantity_rejected() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    with pytest.raises(InvalidTransactionError):
        manager.buy_shares("acct1", "AAPL", 0)
    with pytest.raises(InvalidTransactionError):
        manager.buy_shares("acct1", "AAPL", -1)


def test_sell_shares_updates_holdings_and_cash() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    manager.buy_shares("acct1", "AAPL", 3)
    tx = manager.sell_shares("acct1", "AAPL", 2)
    account = manager.get_account("acct1")
    assert account.cash_balance == 900.0
    assert account.holdings == {"AAPL": 1}
    assert tx.type == "sell"
    assert tx.total_value == 200.0


def test_sell_shares_removes_symbol_at_zero() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    manager.buy_shares("acct1", "AAPL", 2)
    manager.sell_shares("acct1", "AAPL", 2)
    assert manager.get_holdings("acct1") == {}


def test_sell_shares_rejects_insufficient_holdings() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    manager.buy_shares("acct1", "AAPL", 1)
    with pytest.raises(InsufficientHoldingsError):
        manager.sell_shares("acct1", "AAPL", 2)


def test_sell_shares_invalid_quantity_rejected() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    with pytest.raises(InvalidTransactionError):
        manager.sell_shares("acct1", "AAPL", 0)
    with pytest.raises(InvalidTransactionError):
        manager.sell_shares("acct1", "AAPL", -1)


def test_holdings_copy_is_returned() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    manager.buy_shares("acct1", "AAPL", 1)
    holdings = manager.get_holdings("acct1")
    holdings["AAPL"] = 999
    assert manager.get_holdings("acct1") == {"AAPL": 1}


def test_transaction_history_order() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice")
    manager.deposit("acct1", 100.0)
    manager.withdraw("acct1", 25.0)
    manager.buy_shares("acct1", "AAPL", 1)
    manager.sell_shares("acct1", "AAPL", 1)
    txs = manager.get_transactions("acct1")
    assert [tx.type for tx in txs] == ["deposit", "withdraw", "buy", "sell"]
    assert [tx.transaction_id for tx in txs] == [1, 2, 3, 4]


def test_portfolio_value_calculation() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    manager.buy_shares("acct1", "AAPL", 2)
    manager.buy_shares("acct1", "TSLA", 1)
    assert manager.get_portfolio_value("acct1") == 1000.0
    manager.price_provider = lambda symbol: {"AAPL": 110.0, "TSLA": 210.0}[symbol]
    assert manager.get_portfolio_value("acct1") == 1030.0


def test_profit_loss_calculation() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    manager.buy_shares("acct1", "AAPL", 2)
    manager.price_provider = lambda symbol: {"AAPL": 120.0, "TSLA": 200.0, "GOOGL": 150.0}[symbol]
    assert manager.get_profit_loss("acct1") == 40.0


def test_account_summary() -> None:
    manager = make_manager()
    manager.create_account("acct1", "Alice", 1000.0)
    summary = manager.get_account_summary("acct1")
    assert summary["account_id"] == "acct1"
    assert summary["owner_name"] == "Alice"
    assert summary["cash_balance"] == 1000.0
    assert summary["initial_deposit_total"] == 1000.0
    assert summary["holdings"] == {}
    assert summary["transaction_count"] == 1


def test_transaction_to_dict() -> None:
    manager = make_manager()
    account = manager.create_account("acct1", "Alice", 100.0)
    tx_dict = transaction_to_dict(account.transactions[0])
    assert tx_dict["type"] == "deposit"
    assert tx_dict["cash_amount"] == 100.0


def test_account_not_found() -> None:
    manager = make_manager()
    with pytest.raises(AccountNotFoundError):
        manager.get_account("missing")
