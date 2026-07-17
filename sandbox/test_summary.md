from __future__ import annotations

import unittest

from account_manager import (
    Account,
    AccountError,
    AccountManager,
    AccountNotFoundError,
    InsufficientFundsError,
    InsufficientHoldingsError,
    InvalidTransactionError,
    account_to_dict,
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


class AccountManagerTests(unittest.TestCase):
    def test_create_account(self) -> None:
        manager = make_manager()
        account = manager.create_account("acct1", "Alice")
        self.assertEqual(account.account_id, "acct1")
        self.assertEqual(account.owner_name, "Alice")
        self.assertEqual(account.cash_balance, 0.0)
        self.assertEqual(account.initial_deposit_total, 0.0)
        self.assertEqual(account.holdings, {})
        self.assertEqual(len(account.transactions), 0)

    def test_create_account_with_initial_deposit(self) -> None:
        manager = make_manager()
        account = manager.create_account("acct1", "Alice", 500.0)
        self.assertEqual(account.cash_balance, 500.0)
        self.assertEqual(account.initial_deposit_total, 500.0)
        self.assertEqual(len(account.transactions), 1)
        tx = account.transactions[0]
        self.assertEqual(tx.type, "deposit")
        self.assertEqual(tx.cash_amount, 500.0)
        self.assertEqual(tx.total_value, 500.0)

    def test_duplicate_account_rejected(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice")
        with self.assertRaises(AccountError):
            manager.create_account("acct1", "Bob")

    def test_negative_initial_deposit_rejected(self) -> None:
        manager = make_manager()
        with self.assertRaises(InvalidTransactionError):
            manager.create_account("acct1", "Alice", -1.0)

    def test_deposit_increases_cash(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice")
        tx = manager.deposit("acct1", 250.0)
        account = manager.get_account("acct1")
        self.assertEqual(account.cash_balance, 250.0)
        self.assertEqual(account.initial_deposit_total, 250.0)
        self.assertEqual(tx.type, "deposit")

    def test_withdraw_decreases_cash(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 500.0)
        manager.withdraw("acct1", 200.0)
        account = manager.get_account("acct1")
        self.assertEqual(account.cash_balance, 300.0)
        self.assertEqual(account.initial_deposit_total, 500.0)

    def test_withdraw_rejects_insufficient_funds(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 100.0)
        with self.assertRaises(InsufficientFundsError):
            manager.withdraw("acct1", 200.0)

    def test_zero_or_negative_deposit_rejected(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice")
        with self.assertRaises(InvalidTransactionError):
            manager.deposit("acct1", 0)
        with self.assertRaises(InvalidTransactionError):
            manager.deposit("acct1", -10)

    def test_zero_or_negative_withdrawal_rejected(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 100.0)
        with self.assertRaises(InvalidTransactionError):
            manager.withdraw("acct1", 0)
        with self.assertRaises(InvalidTransactionError):
            manager.withdraw("acct1", -10)

    def test_buy_shares_updates_holdings_and_cash(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        tx = manager.buy_shares("acct1", "AAPL", 3)
        account = manager.get_account("acct1")
        self.assertEqual(account.cash_balance, 700.0)
        self.assertEqual(account.holdings, {"AAPL": 3})
        self.assertEqual(tx.type, "buy")
        self.assertEqual(tx.symbol, "AAPL")
        self.assertEqual(tx.quantity, 3)
        self.assertEqual(tx.share_price, 100.0)
        self.assertEqual(tx.total_value, 300.0)

    def test_buy_shares_rejects_insufficient_funds(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 100.0)
        with self.assertRaises(InsufficientFundsError):
            manager.buy_shares("acct1", "TSLA", 1)

    def test_buy_shares_invalid_quantity_rejected(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        with self.assertRaises(InvalidTransactionError):
            manager.buy_shares("acct1", "AAPL", 0)
        with self.assertRaises(InvalidTransactionError):
            manager.buy_shares("acct1", "AAPL", -1)

    def test_sell_shares_updates_holdings_and_cash(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        manager.buy_shares("acct1", "AAPL", 3)
        tx = manager.sell_shares("acct1", "AAPL", 2)
        account = manager.get_account("acct1")
        self.assertEqual(account.cash_balance, 900.0)
        self.assertEqual(account.holdings, {"AAPL": 1})
        self.assertEqual(tx.type, "sell")
        self.assertEqual(tx.total_value, 200.0)

    def test_sell_shares_removes_symbol_at_zero(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        manager.buy_shares("acct1", "AAPL", 2)
        manager.sell_shares("acct1", "AAPL", 2)
        self.assertEqual(manager.get_holdings("acct1"), {})

    def test_sell_shares_rejects_insufficient_holdings(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        manager.buy_shares("acct1", "AAPL", 1)
        with self.assertRaises(InsufficientHoldingsError):
            manager.sell_shares("acct1", "AAPL", 2)

    def test_sell_shares_invalid_quantity_rejected(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        with self.assertRaises(InvalidTransactionError):
            manager.sell_shares("acct1", "AAPL", 0)
        with self.assertRaises(InvalidTransactionError):
            manager.sell_shares("acct1", "AAPL", -1)

    def test_holdings_copy_is_returned(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        manager.buy_shares("acct1", "AAPL", 1)
        holdings = manager.get_holdings("acct1")
        holdings["AAPL"] = 999
        self.assertEqual(manager.get_holdings("acct1"), {"AAPL": 1})

    def test_transaction_history_order(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice")
        manager.deposit("acct1", 100.0)
        manager.withdraw("acct1", 25.0)
        manager.buy_shares("acct1", "AAPL", 1)
        manager.sell_shares("acct1", "AAPL", 1)
        txs = manager.get_transactions("acct1")
        self.assertEqual([tx.type for tx in txs], ["deposit", "withdraw", "buy", "sell"])
        self.assertEqual([tx.transaction_id for tx in txs], [1, 2, 3, 4])

    def test_portfolio_value_calculation(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        manager.buy_shares("acct1", "AAPL", 2)
        manager.buy_shares("acct1", "TSLA", 1)
        self.assertEqual(manager.get_portfolio_value("acct1"), 1000.0)
        manager.price_provider = lambda symbol: {"AAPL": 110.0, "TSLA": 210.0}[symbol]
        self.assertEqual(manager.get_portfolio_value("acct1"), 1030.0)

    def test_profit_loss_calculation(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        manager.buy_shares("acct1", "AAPL", 2)
        manager.price_provider = lambda symbol: {"AAPL": 120.0, "TSLA": 200.0, "GOOGL": 150.0}[symbol]
        self.assertEqual(manager.get_profit_loss("acct1"), 40.0)

    def test_account_summary(self) -> None:
        manager = make_manager()
        manager.create_account("acct1", "Alice", 1000.0)
        summary = manager.get_account_summary("acct1")
        self.assertEqual(summary["account_id"], "acct1")
        self.assertEqual(summary["owner_name"], "Alice")
        self.assertEqual(summary["cash_balance"], 1000.0)
        self.assertEqual(summary["initial_deposit_total"], 1000.0)
        self.assertEqual(summary["holdings"], {})
        self.assertEqual(summary["transaction_count"], 1)

    def test_transaction_to_dict(self) -> None:
        manager = make_manager()
        account = manager.create_account("acct1", "Alice", 100.0)
        tx_dict = transaction_to_dict(account.transactions[0])
        self.assertEqual(tx_dict["type"], "deposit")
        self.assertEqual(tx_dict["cash_amount"], 100.0)

    def test_account_to_dict(self) -> None:
        account = Account(account_id="acct1", owner_name="Alice")
        data = account_to_dict(account)
        self.assertEqual(data["account_id"], "acct1")
        self.assertEqual(data["owner_name"], "Alice")
        self.assertEqual(data["holdings"], {})
        self.assertEqual(data["transactions"], [])

    def test_account_not_found(self) -> None:
        manager = make_manager()
        with self.assertRaises(AccountNotFoundError):
            manager.get_account("missing")


if __name__ == "__main__":
    unittest.main()