from __future__ import annotations

from html import escape

import gradio as gr

from account_manager import (
    AccountError,
    AccountManager,
    InsufficientFundsError,
    InsufficientHoldingsError,
    InvalidTransactionError,
)


def fixed_price_provider(symbol: str) -> float:
    prices = {"AAPL": 100.0, "TSLA": 200.0, "GOOGL": 150.0}
    if symbol not in prices:
        raise ValueError(f"Unknown symbol: {symbol}")
    return prices[symbol]


manager = AccountManager(price_provider=fixed_price_provider)


PALETTE_CSS = """
:root {
  --brand-gold: #ecad0a;
  --brand-blue: #209dd7;
  --brand-purple: #753991;
  --bg: #ffffff;
  --bg-soft: #f6f7f9;
  --surface: rgba(255,255,255,0.9);
  --text: #1f2937;
  --muted: #6b7280;
  --border: #d7dbe2;
  --success-bg: #ecfdf5;
  --success-text: #047857;
  --error-bg: #fef2f2;
  --error-text: #b91c1c;
}

.dark {
  --bg: #0f172a;
  --bg-soft: #111827;
  --surface: rgba(17,24,39,0.9);
  --text: #e5e7eb;
  --muted: #9ca3af;
  --border: #334155;
  --success-bg: rgba(4,120,87,0.18);
  --success-text: #6ee7b7;
  --error-bg: rgba(185,28,28,0.18);
  --error-text: #fca5a5;
}

.gradio-container {
  background: linear-gradient(180deg, var(--bg-soft), var(--bg));
  color: var(--text);
}

#hero {
  border: 1px solid var(--border);
  background: linear-gradient(135deg, rgba(32,157,215,0.10), rgba(117,57,145,0.10) 55%, rgba(236,173,10,0.12));
  border-radius: 20px;
  padding: 22px 22px 16px 22px;
  margin-bottom: 12px;
}

#hero h1 {
  margin: 0 0 8px 0;
  font-size: 2rem;
}

#hero p {
  margin: 0;
  color: var(--muted);
  line-height: 1.5;
}

.brand-pill {
  display: inline-block;
  padding: 0.32rem 0.7rem;
  border-radius: 999px;
  font-size: 0.82rem;
  font-weight: 700;
  margin-right: 0.35rem;
  margin-top: 0.35rem;
  border: 1px solid var(--border);
}

.pill-gold { background: rgba(236,173,10,0.16); color: var(--text); }
.pill-blue { background: rgba(32,157,215,0.14); color: var(--text); }
.pill-purple { background: rgba(117,57,145,0.14); color: var(--text); }

.section-card {
  border: 1px solid var(--border);
  border-radius: 18px;
  padding: 16px;
  background: var(--surface);
  box-shadow: 0 8px 24px rgba(0,0,0,0.06);
}

.small-note {
  color: var(--muted);
  font-size: 0.92rem;
}

.status-success {
  border: 1px solid rgba(4,120,87,0.25);
  background: var(--success-bg);
  color: var(--success-text);
  padding: 12px 14px;
  border-radius: 14px;
}

.status-error {
  border: 1px solid rgba(185,28,28,0.25);
  background: var(--error-bg);
  color: var(--error-text);
  padding: 12px 14px;
  border-radius: 14px;
}

.status-neutral {
  border: 1px solid var(--border);
  background: rgba(127,127,127,0.06);
  padding: 12px 14px;
  border-radius: 14px;
}
"""


def _format_error(exc: Exception) -> str:
    if isinstance(exc, (InsufficientFundsError, InsufficientHoldingsError, InvalidTransactionError, AccountError)):
        return f"<div class='status-error'><strong>Error:</strong> {escape(str(exc))}</div>"
    return f"<div class='status-error'><strong>Error:</strong> {escape(str(exc))}</div>"


def _format_success(message: str) -> str:
    return f"<div class='status-success'>{message}</div>"


def _format_neutral(message: str) -> str:
    return f"<div class='status-neutral'>{message}</div>"


def _money(value: float) -> str:
    return f"${value:,.2f}"


def ui_create_account(account_id: str, owner_name: str, initial_deposit: float) -> str:
    try:
        account = manager.create_account(account_id.strip(), owner_name.strip(), float(initial_deposit or 0.0))
        return _format_success(
            f"Created account <strong>{escape(account.account_id)}</strong> for <strong>{escape(account.owner_name)}</strong>."
        )
    except Exception as exc:
        return _format_error(exc)


def ui_deposit(account_id: str, amount: float) -> str:
    try:
        tx = manager.deposit(account_id.strip(), float(amount))
        return _format_success(f"Deposit completed for <strong>{escape(account_id.strip())}</strong>: {_money(tx.cash_amount)}.")
    except Exception as exc:
        return _format_error(exc)


def ui_withdraw(account_id: str, amount: float) -> str:
    try:
        tx = manager.withdraw(account_id.strip(), float(amount))
        return _format_success(f"Withdrawal completed for <strong>{escape(account_id.strip())}</strong>: {_money(tx.cash_amount)}.")
    except Exception as exc:
        return _format_error(exc)


def ui_buy(account_id: str, symbol: str, quantity: int) -> str:
    try:
        tx = manager.buy_shares(account_id.strip(), symbol.strip().upper(), int(quantity))
        return _format_success(
            f"Bought <strong>{tx.quantity}</strong> shares of <strong>{escape(tx.symbol or '')}</strong> at <strong>{_money(tx.share_price or 0.0)}</strong> each."
        )
    except Exception as exc:
        return _format_error(exc)


def ui_sell(account_id: str, symbol: str, quantity: int) -> str:
    try:
        tx = manager.sell_shares(account_id.strip(), symbol.strip().upper(), int(quantity))
        return _format_success(
            f"Sold <strong>{tx.quantity}</strong> shares of <strong>{escape(tx.symbol or '')}</strong> at <strong>{_money(tx.share_price or 0.0)}</strong> each."
        )
    except Exception as exc:
        return _format_error(exc)


def ui_refresh_summary(account_id: str):
    try:
        account = manager.get_account(account_id.strip())
        summary = manager.get_account_summary(account.account_id)
        holdings_rows = [[symbol, quantity] for symbol, quantity in sorted(summary["holdings"].items())]
        tx_rows = [
            [
                tx.transaction_id,
                tx.timestamp.isoformat(timespec="seconds"),
                tx.type,
                tx.symbol or "",
                tx.quantity if tx.quantity is not None else "",
                f"{tx.cash_amount:,.2f}",
                f"{tx.share_price:,.2f}" if tx.share_price is not None else "",
                f"{tx.total_value:,.2f}",
                tx.note or "",
            ]
            for tx in manager.get_transactions(account.account_id)
        ]
        summary_md = (
            f"<div class='section-card'>"
            f"<h3 style='margin-top:0'>Account Summary</h3>"
            f"<p><strong>Account:</strong> {escape(summary['account_id'])}<br>"
            f"<strong>Owner:</strong> {escape(summary['owner_name'])}<br>"
            f"<strong>Cash Balance:</strong> {_money(summary['cash_balance'])}<br>"
            f"<strong>Initial Deposits:</strong> {_money(summary['initial_deposit_total'])}<br>"
            f"<strong>Portfolio Value:</strong> {_money(summary['portfolio_value'])}<br>"
            f"<strong>Profit / Loss:</strong> {_money(summary['profit_loss'])}<br>"
            f"<strong>Transactions:</strong> {summary['transaction_count']}</p>"
            f"</div>"
        )
        holdings_display = holdings_rows if holdings_rows else [["-", 0]]
        tx_display = tx_rows if tx_rows else [["-", "-", "-", "-", "-", "-", "-", "-", "No transactions yet"]]
        return summary_md, holdings_display, tx_display
    except Exception as exc:
        return _format_error(exc), [["-", 0]], [["-", "-", "-", "-", "-", "-", "-", "-", "-"]]


def build_app() -> gr.Blocks:
    with gr.Blocks(css=PALETTE_CSS, theme=gr.themes.Soft(primary_hue="blue", secondary_hue="purple", neutral_hue="slate")) as demo:
        gr.Markdown(
            """
            <div id="hero">
              <h1>Trading Simulation Account Management</h1>
              <p>
                Create an account, manage cash, buy and sell shares, and review holdings, profit/loss, and transaction history.
              </p>
              <div style="margin-top:10px;">
                <span class="brand-pill pill-gold">#ecad0a</span>
                <span class="brand-pill pill-blue">#209dd7</span>
                <span class="brand-pill pill-purple">#753991</span>
              </div>
            </div>
            """
        )

        with gr.Tabs():
            with gr.Tab("Account Setup"):
                with gr.Row():
                    with gr.Column(scale=2):
                        account_id_input = gr.Textbox(label="Account ID", placeholder="e.g. demo-001")
                        owner_name_input = gr.Textbox(label="Owner Name", placeholder="e.g. Jordan Lee")
                        initial_deposit_input = gr.Number(label="Initial Deposit", value=0.0, precision=2)
                        create_account_button = gr.Button(value="Create Account", variant="primary")
                    with gr.Column(scale=3):
                        account_status_output = gr.HTML(value=_format_neutral("Create an account to begin."))

                create_account_button.click(
                    fn=ui_create_account,
                    inputs=[account_id_input, owner_name_input, initial_deposit_input],
                    outputs=[account_status_output],
                )
                account_id_input.submit(
                    fn=ui_create_account,
                    inputs=[account_id_input, owner_name_input, initial_deposit_input],
                    outputs=[account_status_output],
                )

            with gr.Tab("Cash Operations"):
                with gr.Row():
                    with gr.Column(scale=2):
                        selected_account_id_input = gr.Textbox(label="Account ID", placeholder="Enter an existing account id")
                        deposit_amount_input = gr.Number(label="Deposit Amount", value=0.0, precision=2)
                        withdraw_amount_input = gr.Number(label="Withdraw Amount", value=0.0, precision=2)
                        with gr.Row():
                            deposit_button = gr.Button(value="Deposit", variant="primary")
                            withdraw_button = gr.Button(value="Withdraw")
                    with gr.Column(scale=3):
                        cash_status_output = gr.HTML(value=_format_neutral("Use this panel to manage cash balances."))

                deposit_button.click(ui_deposit, [selected_account_id_input, deposit_amount_input], [cash_status_output])
                withdraw_button.click(ui_withdraw, [selected_account_id_input, withdraw_amount_input], [cash_status_output])

            with gr.Tab("Trading"):
                with gr.Row():
                    with gr.Column(scale=2):
                        trade_account_id_input = gr.Textbox(label="Account ID", placeholder="Enter an existing account id")
                        symbol_input = gr.Textbox(label="Symbol", placeholder="AAPL, TSLA, GOOGL")
                        quantity_input = gr.Number(label="Quantity", value=1, precision=0)
                        with gr.Row():
                            buy_button = gr.Button(value="Buy Shares", variant="primary")
                            sell_button = gr.Button(value="Sell Shares")
                    with gr.Column(scale=3):
                        trade_status_output = gr.HTML(value=_format_neutral("Trade activity will appear here."))

                buy_button.click(ui_buy, [trade_account_id_input, symbol_input, quantity_input], [trade_status_output])
                sell_button.click(ui_sell, [trade_account_id_input, symbol_input, quantity_input], [trade_status_output])

            with gr.Tab("Reports"):
                with gr.Row():
                    with gr.Column(scale=2):
                        report_account_id_input = gr.Textbox(label="Account ID", placeholder="Enter an existing account id")
                        refresh_summary_button = gr.Button(value="Refresh Summary", variant="primary")
                        report_hint = gr.Markdown(
                            """
                            <div class='small-note'>
                            Review current holdings, transaction history, portfolio value, and profit/loss.
                            </div>
                            """
                        )
                    with gr.Column(scale=3):
                        summary_output = gr.HTML(value=_format_neutral("Select an account and refresh to view its summary."))

                holdings_output = gr.Dataframe(
                    label="Holdings",
                    headers=["Symbol", "Quantity"],
                    interactive=False,
                    row_count=(1, "dynamic"),
                    column_count=(2, "fixed"),
                    value=[["-", 0]],
                )
                transactions_output = gr.Dataframe(
                    label="Transactions",
                    headers=["ID", "Timestamp", "Type", "Symbol", "Quantity", "Cash Amount", "Share Price", "Total Value", "Note"],
                    interactive=False,
                    row_count=(1, "dynamic"),
                    column_count=(9, "fixed"),
                    value=[["-", "-", "-", "-", "-", "-", "-", "-", "-"]],
                )

                refresh_summary_button.click(
                    fn=ui_refresh_summary,
                    inputs=[report_account_id_input],
                    outputs=[summary_output, holdings_output, transactions_output],
                )
                report_account_id_input.submit(
                    fn=ui_refresh_summary,
                    inputs=[report_account_id_input],
                    outputs=[summary_output, holdings_output, transactions_output],
                )

    return demo


app = build_app()


if __name__ == "__main__":
    app.launch()
