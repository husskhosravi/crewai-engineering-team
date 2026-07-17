# Detailed Design: Trading Simulation Account Management System

## 1) Goal

Build a simple per-user account management system for a trading simulation platform that supports:

- Creating an account
- Depositing funds
- Withdrawing funds
- Recording buy/sell share transactions with quantity
- Calculating:
  - total portfolio value
  - profit/loss relative to initial deposit
- Reporting:
  - current holdings
  - current profit/loss
  - full transaction history
- Enforcing constraints:
  - no negative cash balance
  - no buying more shares than available cash allows
  - no selling more shares than currently held

The system uses a provided `get_share_price(symbol)` function. A test implementation returns fixed prices for `AAPL`, `TSLA`, and `GOOGL`.

All code must live in the same directory, and the project uses `uv` with `gradio` installed.

---

## 2) Proposed File Structure

All files in one directory:

- `account_manager.py` — backend domain logic
- `app.py` — Gradio frontend
- `test_account_manager.py` — unit tests

---

## 3) Backend Design

### 3.1 Responsibilities

The backend should own all business rules and state mutation:

- account creation
- cash balance tracking
- share holdings tracking
- transaction recording
- portfolio valuation
- profit/loss computation
- validation and error handling

The frontend must not implement business logic; it only calls backend methods and displays results.

---

### 3.2 Domain Model

#### `TransactionType`
A simple string-based enum concept is sufficient.

Valid types:
- `"deposit"`
- `"withdraw"`
- `"buy"`
- `"sell"`

---

#### `Transaction`
A record of one account operation.

Recommended fields:

- `transaction_id: int`
- `timestamp: datetime`
- `type: str`
- `symbol: str | None`
- `quantity: int | None`
- `cash_amount: float`
- `share_price: float | None`
- `total_value: float`
- `note: str | None`

Notes:
- Deposits and withdrawals use `cash_amount`.
- Buy/sell use `symbol`, `quantity`, `share_price`, `total_value`.
- `note` is optional and useful for failure explanations or audit messages.

---

#### `Account`
Represents a single user account.

Recommended fields:

- `account_id: str`
- `owner_name: str`
- `initial_deposit_total: float`
- `cash_balance: float`
- `holdings: dict[str, int]`
- `transactions: list[Transaction]`
- `created_at: datetime`

Important:
- `initial_deposit_total` should track cumulative deposits only.
- Profit/loss is measured against this deposited capital baseline.

---

### 3.3 Backend Classes and Functions

## Module: `account_manager.py`

### Exceptions

#### `AccountError(Exception)`
Base exception for account-related failures.

#### `AccountNotFoundError(AccountError)`
Raised when the requested account does not exist.

#### `InvalidTransactionError(AccountError)`
Raised for invalid operations like negative amounts or invalid quantities.

#### `InsufficientFundsError(AccountError)`
Raised when a withdrawal or buy would exceed available cash.

#### `InsufficientHoldingsError(AccountError)`
Raised when a sell exceeds current holdings.

---

### Price Provider Interface

The system must depend on a price lookup function:

#### `get_share_price(symbol: str) -> float`
External function provided by the environment or a test stub.

Backend should not implement pricing logic internally. It should call this function when valuing holdings or executing buy/sell transactions.

---

### Main Service Class

#### `class AccountManager`
Manages all accounts and operations.

##### Constructor
`def __init__(self, price_provider: Callable[[str], float]) -> None`

Responsibilities:
- store `price_provider`
- initialize account registry

Internal state:
- `accounts: dict[str, Account]`

---

### Account lifecycle

#### `def create_account(self, account_id: str, owner_name: str, initial_deposit: float = 0.0) -> Account`
Creates a new account.

Rules:
- `account_id` must be unique
- `initial_deposit` must be non-negative
- if `initial_deposit > 0`, it is applied as starting cash and counted in `initial_deposit_total`
- record a deposit transaction if initial deposit is non-zero

Returns:
- created `Account`

Raises:
- `InvalidTransactionError`
- `AccountError` if duplicate account id is used

---

#### `def get_account(self, account_id: str) -> Account`
Fetches an existing account.

Raises:
- `AccountNotFoundError`

---

### Cash operations

#### `def deposit(self, account_id: str, amount: float) -> Transaction`
Adds cash to the account.

Rules:
- `amount > 0`
- increase `cash_balance`
- increase `initial_deposit_total`
- record transaction

Raises:
- `InvalidTransactionError`

Returns:
- deposit transaction

---

#### `def withdraw(self, account_id: str, amount: float) -> Transaction`
Withdraws cash from the account.

Rules:
- `amount > 0`
- withdrawal cannot cause `cash_balance < 0`
- record transaction

Raises:
- `InvalidTransactionError`
- `InsufficientFundsError`

Returns:
- withdrawal transaction

---

### Trading operations

#### `def buy_shares(self, account_id: str, symbol: str, quantity: int) -> Transaction`
Buys shares.

Rules:
- `quantity > 0`
- obtain current share price using `price_provider(symbol)`
- total cost = `quantity * price`
- account must have enough cash
- decrease cash balance
- increase holdings for `symbol`
- record transaction

Raises:
- `InvalidTransactionError`
- `InsufficientFundsError`
- optionally `ValueError` if symbol is unknown in price provider, depending on implementation decision

Returns:
- buy transaction

---

#### `def sell_shares(self, account_id: str, symbol: str, quantity: int) -> Transaction`
Sells shares.

Rules:
- `quantity > 0`
- account must hold at least `quantity` shares of `symbol`
- obtain current share price using `price_provider(symbol)`
- total proceeds = `quantity * price`
- increase cash balance
- decrease holdings for `symbol`
- remove symbol from holdings if quantity reaches zero
- record transaction

Raises:
- `InvalidTransactionError`
- `InsufficientHoldingsError`

Returns:
- sell transaction

---

### Reporting

#### `def get_holdings(self, account_id: str) -> dict[str, int]`
Returns current share holdings.

Notes:
- return a copy, not the internal dict
- empty dict if no holdings

Raises:
- `AccountNotFoundError`

---

#### `def get_transactions(self, account_id: str) -> list[Transaction]`
Returns all transactions in chronological order.

Notes:
- return a copy of the list
- optionally support filtering in a later extension, but not required now

Raises:
- `AccountNotFoundError`

---

#### `def get_portfolio_value(self, account_id: str) -> float`
Returns:

cash_balance + sum(quantity * current_market_price for each holding)

Raises:
- `AccountNotFoundError`

---

#### `def get_profit_loss(self, account_id: str) -> float`
Returns:

current_portfolio_value - initial_deposit_total

Interpretation:
- positive means profit
- negative means loss

Raises:
- `AccountNotFoundError`

---

#### `def get_account_summary(self, account_id: str) -> dict[str, Any]`
Convenience method for frontend display.

Suggested returned keys:
- `account_id`
- `owner_name`
- `cash_balance`
- `initial_deposit_total`
- `holdings`
- `portfolio_value`
- `profit_loss`
- `transaction_count`

Raises:
- `AccountNotFoundError`

---

### Internal Helper Methods

These should remain private to the backend class.

#### `def _validate_positive_amount(self, amount: float, field_name: str) -> None`
Ensures amount is strictly positive.

#### `def _validate_positive_quantity(self, quantity: int) -> None`
Ensures quantity is a positive integer.

#### `def _get_account_or_raise(self, account_id: str) -> Account`
Internal account lookup.

#### `def _record_transaction(self, account: Account, transaction: Transaction) -> None`
Appends transaction to account history.

#### `def _current_holding_value(self, account: Account) -> float`
Computes market value of holdings only.

---

### Suggested Data Formatting Helpers

These are useful for frontend display, but can also be used in tests.

#### `def transaction_to_dict(transaction: Transaction) -> dict[str, Any]`
Converts a transaction to a serializable dict.

#### `def account_to_dict(account: Account) -> dict[str, Any]`
Converts account state to a serializable dict.

---

## 4) Backend Behavior and Validation Rules

### 4.1 Account creation
- Initial cash starts at zero unless an initial deposit is supplied.
- Creating an account with a non-zero initial deposit should record a deposit transaction.
- `initial_deposit_total` must include all deposits, including initial deposit.

### 4.2 Deposits
- Must be positive.
- Increase cash balance.
- Count toward initial deposit total.

### 4.3 Withdrawals
- Must be positive.
- Cannot leave cash negative.

### 4.4 Buys
- Must be positive quantity.
- Uses current market price.
- Must not exceed available cash.
- Cash decreases immediately on execution.
- Holdings increase immediately on execution.

### 4.5 Sells
- Must be positive quantity.
- Must not exceed current holdings.
- Cash increases immediately on execution.
- Holdings decrease immediately on execution.

### 4.6 Portfolio value
Portfolio value is marked-to-market using the latest price from `get_share_price(symbol)`.

Formula:

`portfolio_value = cash_balance + sum(holdings[symbol] * get_share_price(symbol))`

### 4.7 Profit/Loss
Profit/loss compares current portfolio value to total deposited capital:

`pnl = portfolio_value - initial_deposit_total`

This treats withdrawals as reducing current cash but not reducing initial deposit basis.

---

## 5) Frontend Design

## Module: `app.py`

The frontend must be a Gradio 6 app that exposes the main account workflows in a simple interface.

### 5.1 Frontend Goals

- Create account
- Deposit
- Withdraw
- Buy shares
- Sell shares
- View holdings
- View transaction history
- View portfolio value and P/L

### 5.2 Gradio 6 API Guidance for Frontend Engineer

These are important implementation notes for Gradio 6:

1. Use `gr.Blocks()` as the app container.
2. Use `gr.State()` to hold the currently selected account id or account context if needed.
3. Use component constructors directly; in Gradio 6, returning a component constructor inside an event handler can be used as an update pattern, but for this app the simpler pattern is preferred:
   - return plain values for outputs
   - or return `gr.update(...)` when changing component properties
4. For event wiring:
   - `button.click(fn=..., inputs=[...], outputs=[...])`
   - `textbox.submit(fn=..., inputs=[...], outputs=[...])`
   - `component.change(fn=..., inputs=[...], outputs=[...])`
5. Gradio 6 component constructor kwargs to use:
   - `gr.Textbox(value=..., label=..., lines=..., interactive=..., visible=...)`
   - `gr.Number(value=..., label=..., interactive=..., visible=..., precision=...)`
   - `gr.Button(value=..., interactive=..., visible=...)`
   - `gr.Dataframe(value=..., label=..., interactive=..., visible=..., row_count=..., column_count=...)`
   - `gr.Markdown(value=..., visible=...)`
   - `gr.State(value=...)`
6. If updating an output component’s value, return the new value in the matching output position.
7. If updating multiple outputs, return a tuple/list with exactly one item per output.
8. Use `gr.Tabs()` and `gr.Tab(...)` to organize the interface.
9. Use `gr.Row()` and `gr.Column()` for layout.
10. For read-only results, set `interactive=False` where appropriate.

### 5.3 Recommended UI Layout

Use tabs:

#### Tab 1: Account Setup
Components:
- `account_id_input: gr.Textbox`
- `owner_name_input: gr.Textbox`
- `initial_deposit_input: gr.Number`
- `create_account_button: gr.Button`
- `account_status_output: gr.Markdown`

#### Tab 2: Cash Operations
Components:
- `selected_account_id_input: gr.Textbox`
- `deposit_amount_input: gr.Number`
- `withdraw_amount_input: gr.Number`
- `deposit_button: gr.Button`
- `withdraw_button: gr.Button`
- `cash_status_output: gr.Markdown`

#### Tab 3: Trading
Components:
- `trade_account_id_input: gr.Textbox`
- `symbol_input: gr.Textbox`
- `quantity_input: gr.Number`
- `buy_button: gr.Button`
- `sell_button: gr.Button`
- `trade_status_output: gr.Markdown`

#### Tab 4: Reports
Components:
- `report_account_id_input: gr.Textbox`
- `refresh_summary_button: gr.Button`
- `summary_output: gr.JSON` or `gr.Markdown`
- `holdings_output: gr.Dataframe` or `gr.JSON`
- `transactions_output: gr.Dataframe` or `gr.JSON`

### 5.4 Frontend Functions

All frontend callbacks should call backend methods and convert results into displayable strings/dicts/lists.

#### `def ui_create_account(account_id: str, owner_name: str, initial_deposit: float) -> str`
Creates an account and returns a status message.

#### `def ui_deposit(account_id: str, amount: float) -> str`
Deposits cash and returns a status message.

#### `def ui_withdraw(account_id: str, amount: float) -> str`
Withdraws cash and returns a status message.

#### `def ui_buy(account_id: str, symbol: str, quantity: int) -> str`
Buys shares and returns a status message.

#### `def ui_sell(account_id: str, symbol: str, quantity: int) -> str`
Sells shares and returns a status message.

#### `def ui_refresh_summary(account_id: str) -> tuple`
Returns report data for summary, holdings, and transactions display.

Suggested return values:
- summary markdown string or dict
- holdings table data
- transactions table data

### 5.5 Gradio Component Return Guidance

For event outputs, use matching return shape. Example mapping:

- `summary_output` may receive:
  - a markdown string
- `holdings_output` may receive:
  - list of `[symbol, quantity]`
- `transactions_output` may receive:
  - list of rows with transaction fields

If using `gr.Dataframe`, return something dataframe-like such as:
- list of lists
- dict-like tabular data
- pandas-like structures are not available, so prefer list-of-lists or list-of-dicts if supported by the target component configuration

### 5.6 Frontend Error Presentation

All backend exceptions should be caught in UI handlers and converted into readable messages like:

- `Error: Account not found`
- `Error: Insufficient funds`
- `Error: Not enough shares to sell`

---

## 6) Test Design

## Module: `test_account_manager.py`

The test engineer should write unit tests for backend logic only, not the Gradio UI.

### 6.1 Test Goals

Validate:

- correct account creation
- deposit and withdrawal behavior
- buy/sell behavior
- holdings updates
- transaction logging
- portfolio value calculations
- profit/loss calculations
- all failure cases

### 6.2 Test Approach

Use a deterministic price provider stub inside tests.

Suggested stub behavior:
- `AAPL -> 100.0`
- `TSLA -> 200.0`
- `GOOGL -> 150.0`

### 6.3 Test Categories

#### Account creation
- creates empty account
- creates account with initial deposit
- rejects duplicate account ids
- rejects negative initial deposit

#### Deposits and withdrawals
- deposit increases balance
- withdrawal decreases balance
- withdrawal cannot exceed cash
- zero/negative deposit rejected
- zero/negative withdrawal rejected

#### Buying shares
- buy reduces cash
- buy increases holdings
- cannot buy more than cash allows
- invalid quantity rejected
- unknown symbol behavior defined and tested if implemented

#### Selling shares
- sell increases cash
- sell reduces holdings
- cannot sell more than held
- invalid quantity rejected

#### Holdings reporting
- returns current holdings
- symbol removed when quantity reaches zero

#### Transactions
- transaction list is recorded in order
- transaction fields are correct

#### Portfolio value
- cash plus market value of holdings
- changes with updated price provider output if stub is altered in test

#### Profit/loss
- pnl against initial deposit total
- handles profit and loss cases correctly

### 6.4 Recommended Test Functions

- `def test_create_account() -> None`
- `def test_create_account_with_initial_deposit() -> None`
- `def test_deposit_increases_cash() -> None`
- `def test_withdraw_decreases_cash() -> None`
- `def test_withdraw_rejects_insufficient_funds() -> None`
- `def test_buy_shares_updates_holdings_and_cash() -> None`
- `def test_buy_shares_rejects_insufficient_funds() -> None`
- `def test_sell_shares_updates_holdings_and_cash() -> None`
- `def test_sell_shares_rejects_insufficient_holdings() -> None`
- `def test_portfolio_value_calculation() -> None`
- `def test_profit_loss_calculation() -> None`
- `def test_transaction_history_order() -> None`

---

## 7) Engineer Assignments

## backend_engineer
Build `account_manager.py`.

### Deliverables
- `AccountManager` service class
- domain models `Account`, `Transaction`
- custom exceptions
- integration with `get_share_price(symbol)`
- all validation and reporting functions

### Required method signatures
- `AccountManager.__init__(self, price_provider: Callable[[str], float]) -> None`
- `create_account(self, account_id: str, owner_name: str, initial_deposit: float = 0.0) -> Account`
- `get_account(self, account_id: str) -> Account`
- `deposit(self, account_id: str, amount: float) -> Transaction`
- `withdraw(self, account_id: str, amount: float) -> Transaction`
- `buy_shares(self, account_id: str, symbol: str, quantity: int) -> Transaction`
- `sell_shares(self, account_id: str, symbol: str, quantity: int) -> Transaction`
- `get_holdings(self, account_id: str) -> dict[str, int]`
- `get_transactions(self, account_id: str) -> list[Transaction]`
- `get_portfolio_value(self, account_id: str) -> float`
- `get_profit_loss(self, account_id: str) -> float`
- `get_account_summary(self, account_id: str) -> dict[str, Any]`

---

## frontend_engineer
Build `app.py` using Gradio 6.

### Deliverables
- UI with tabs for account setup, cash operations, trading, and reports
- callbacks that call backend methods
- readable error handling
- display of holdings, transactions, portfolio value, and profit/loss

### Gradio 6 notes to follow exactly
- Use `gr.Blocks`
- Use `gr.Tabs` / `gr.Tab`
- Use `button.click(...)`, `textbox.submit(...)`, `component.change(...)`
- Use `gr.State` for selected account context if needed
- Use component constructors with current Gradio 6 kwargs:
  - `Textbox(value=..., label=..., lines=..., interactive=..., visible=...)`
  - `Number(value=..., label=..., precision=..., interactive=..., visible=...)`
  - `Button(value=..., interactive=..., visible=...)`
  - `Dataframe(value=..., label=..., row_count=..., column_count=..., interactive=..., visible=...)`
  - `Markdown(value=..., visible=...)`
- Return plain values for output components, or `gr.update(...)` only when changing component properties

### Suggested frontend function signatures
- `ui_create_account(account_id: str, owner_name: str, initial_deposit: float) -> str`
- `ui_deposit(account_id: str, amount: float) -> str`
- `ui_withdraw(account_id: str, amount: float) -> str`
- `ui_buy(account_id: str, symbol: str, quantity: int) -> str`
- `ui_sell(account_id: str, symbol: str, quantity: int) -> str`
- `ui_refresh_summary(account_id: str) -> tuple`

---

## test_engineer
Build `test_account_manager.py`.

### Deliverables
- deterministic price-provider stub
- unit tests covering success and failure paths
- focus only on backend module behavior
- verify exact balances, holdings, transaction counts, and P/L outcomes

### Suggested fixtures/helpers
- `def fixed_price_provider(symbol: str) -> float`
- `def make_manager() -> AccountManager`

---

## 8) Acceptance Criteria

The implementation is complete when:

- A user can create an account
- A user can deposit and withdraw cash
- A user can buy and sell shares
- Invalid operations are rejected
- Holdings can be queried at any time
- Portfolio value is calculated with live/current prices via `get_share_price(symbol)`
- Profit/loss is calculated correctly from initial deposits
- Transaction history is retained and reported
- A Gradio 6 UI is available and functional
- Unit tests pass for backend logic

---

## 9) Implementation Notes and Constraints

- Keep everything in one directory; no subdirectories or packages.
- Use only the standard library plus Gradio.
- Do not introduce third-party dependencies beyond Gradio.
- Keep all monetary values as `float` unless the team decides to add `Decimal`; for this task, floats are acceptable.
- Make sure all returned holdings/transactions are copies or serialized views to avoid accidental mutation.
- Ensure frontend callbacks are lightweight and only orchestrate backend calls.

---

## 10) Recommended Execution Order

1. `backend_engineer` implements `account_manager.py`
2. `test_engineer` writes tests against the backend service
3. `frontend_engineer` implements `app.py` against the tested backend API

