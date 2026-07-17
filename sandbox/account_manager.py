from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable


class AccountError(Exception):
    pass


class AccountNotFoundError(AccountError):
    pass


class InvalidTransactionError(AccountError):
    pass


class InsufficientFundsError(AccountError):
    pass


class InsufficientHoldingsError(AccountError):
    pass


@dataclass
class Transaction:
    transaction_id: int
    timestamp: datetime
    type: str
    symbol: str | None = None
    quantity: int | None = None
    cash_amount: float = 0.0
    share_price: float | None = None
    total_value: float = 0.0
    note: str | None = None


@dataclass
class Account:
    account_id: str
    owner_name: str
    initial_deposit_total: float = 0.0
    cash_balance: float = 0.0
    holdings: dict[str, int] = field(default_factory=dict)
    transactions: list[Transaction] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)


def transaction_to_dict(transaction: Transaction) -> dict[str, Any]:
    return {
        "transaction_id": transaction.transaction_id,
        "timestamp": transaction.timestamp.isoformat(),
        "type": transaction.type,
        "symbol": transaction.symbol,
        "quantity": transaction.quantity,
        "cash_amount": transaction.cash_amount,
        "share_price": transaction.share_price,
        "total_value": transaction.total_value,
        "note": transaction.note,
    }


def account_to_dict(account: Account) -> dict[str, Any]:
    return {
        "account_id": account.account_id,
        "owner_name": account.owner_name,
        "initial_deposit_total": account.initial_deposit_total,
        "cash_balance": account.cash_balance,
        "holdings": dict(account.holdings),
        "transactions": [transaction_to_dict(t) for t in account.transactions],
        "created_at": account.created_at.isoformat(),
    }


class AccountManager:
    def __init__(self, price_provider: Callable[[str], float]) -> None:
        self.price_provider = price_provider
        self.accounts: dict[str, Account] = {}
        self._next_transaction_id = 1

    def _validate_positive_amount(self, amount: float, field_name: str) -> None:
        if amount is None or amount <= 0:
            raise InvalidTransactionError(f"{field_name} must be greater than zero")

    def _validate_positive_quantity(self, quantity: int) -> None:
        if not isinstance(quantity, int) or quantity <= 0:
            raise InvalidTransactionError("quantity must be a positive integer")

    def _get_account_or_raise(self, account_id: str) -> Account:
        try:
            return self.accounts[account_id]
        except KeyError as exc:
            raise AccountNotFoundError(f"Account not found: {account_id}") from exc

    def _record_transaction(self, account: Account, transaction: Transaction) -> None:
        account.transactions.append(transaction)

    def _new_transaction(self, **kwargs: Any) -> Transaction:
        tx = Transaction(transaction_id=self._next_transaction_id, timestamp=datetime.utcnow(), **kwargs)
        self._next_transaction_id += 1
        return tx

    def _current_holding_value(self, account: Account) -> float:
        total = 0.0
        for symbol, quantity in account.holdings.items():
            total += quantity * float(self.price_provider(symbol))
        return total

    def create_account(self, account_id: str, owner_name: str, initial_deposit: float = 0.0) -> Account:
        if account_id in self.accounts:
            raise AccountError(f"Account already exists: {account_id}")
        if initial_deposit < 0:
            raise InvalidTransactionError("initial_deposit must be non-negative")
        account = Account(account_id=account_id, owner_name=owner_name)
        self.accounts[account_id] = account
        if initial_deposit > 0:
            account.cash_balance += float(initial_deposit)
            account.initial_deposit_total += float(initial_deposit)
            tx = self._new_transaction(type="deposit", cash_amount=float(initial_deposit), total_value=float(initial_deposit), note="Initial deposit")
            self._record_transaction(account, tx)
        return account

    def get_account(self, account_id: str) -> Account:
        return self._get_account_or_raise(account_id)

    def deposit(self, account_id: str, amount: float) -> Transaction:
        self._validate_positive_amount(amount, "amount")
        account = self._get_account_or_raise(account_id)
        account.cash_balance += float(amount)
        account.initial_deposit_total += float(amount)
        tx = self._new_transaction(type="deposit", cash_amount=float(amount), total_value=float(amount))
        self._record_transaction(account, tx)
        return tx

    def withdraw(self, account_id: str, amount: float) -> Transaction:
        self._validate_positive_amount(amount, "amount")
        account = self._get_account_or_raise(account_id)
        if account.cash_balance < amount:
            raise InsufficientFundsError("Insufficient funds")
        account.cash_balance -= float(amount)
        tx = self._new_transaction(type="withdraw", cash_amount=float(amount), total_value=float(amount))
        self._record_transaction(account, tx)
        return tx

    def buy_shares(self, account_id: str, symbol: str, quantity: int) -> Transaction:
        self._validate_positive_quantity(quantity)
        account = self._get_account_or_raise(account_id)
        price = float(self.price_provider(symbol))
        total_cost = price * quantity
        if account.cash_balance < total_cost:
            raise InsufficientFundsError("Insufficient funds")
        account.cash_balance -= total_cost
        account.holdings[symbol] = account.holdings.get(symbol, 0) + quantity
        tx = self._new_transaction(type="buy", symbol=symbol, quantity=quantity, share_price=price, total_value=total_cost)
        self._record_transaction(account, tx)
        return tx

    def sell_shares(self, account_id: str, symbol: str, quantity: int) -> Transaction:
        self._validate_positive_quantity(quantity)
        account = self._get_account_or_raise(account_id)
        if account.holdings.get(symbol, 0) < quantity:
            raise InsufficientHoldingsError("Not enough shares to sell")
        price = float(self.price_provider(symbol))
        total_proceeds = price * quantity
        account.cash_balance += total_proceeds
        remaining = account.holdings[symbol] - quantity
        if remaining:
            account.holdings[symbol] = remaining
        else:
            del account.holdings[symbol]
        tx = self._new_transaction(type="sell", symbol=symbol, quantity=quantity, share_price=price, total_value=total_proceeds)
        self._record_transaction(account, tx)
        return tx

    def get_holdings(self, account_id: str) -> dict[str, int]:
        account = self._get_account_or_raise(account_id)
        return dict(account.holdings)

    def get_transactions(self, account_id: str) -> list[Transaction]:
        account = self._get_account_or_raise(account_id)
        return list(account.transactions)

    def get_portfolio_value(self, account_id: str) -> float:
        account = self._get_account_or_raise(account_id)
        return account.cash_balance + self._current_holding_value(account)

    def get_profit_loss(self, account_id: str) -> float:
        account = self._get_account_or_raise(account_id)
        return self.get_portfolio_value(account_id) - account.initial_deposit_total

    def get_account_summary(self, account_id: str) -> dict[str, Any]:
        account = self._get_account_or_raise(account_id)
        return {
            "account_id": account.account_id,
            "owner_name": account.owner_name,
            "cash_balance": account.cash_balance,
            "initial_deposit_total": account.initial_deposit_total,
            "holdings": dict(account.holdings),
            "portfolio_value": self.get_portfolio_value(account_id),
            "profit_loss": self.get_profit_loss(account_id),
            "transaction_count": len(account.transactions),
        }
