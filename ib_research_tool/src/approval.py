"""
Approval workflow module for reviewing and approving banker moves.
Provides an interactive interface for reviewing pending moves.
"""

import json
from datetime import datetime
from typing import Optional

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.prompt import Prompt, Confirm

from .database import (
    get_pending_approvals,
    approve_move,
    reject_move,
    get_banker_history,
    search_bankers,
)


console = Console()


def display_pending_moves():
    """Display all pending moves in a formatted table."""
    pending = get_pending_approvals("pending")

    if not pending:
        console.print("[yellow]No pending moves to review.[/yellow]")
        return []

    table = Table(title="Pending Approvals", show_header=True, header_style="bold magenta")
    table.add_column("ID", style="cyan", justify="right")
    table.add_column("Banker Name", style="green")
    table.add_column("From", style="red")
    table.add_column("To", style="blue")
    table.add_column("Title", style="yellow")
    table.add_column("Source", style="dim")
    table.add_column("Date", style="dim")

    for move in pending:
        from_info = move.get('from_firm', '-') or '-'
        if move.get('from_title'):
            from_info = f"{move['from_title']} @ {from_info}"

        to_info = move.get('to_firm', '-')

        table.add_row(
            str(move['id']),
            move['banker_name'],
            from_info,
            to_info,
            move.get('to_title', '-') or '-',
            move.get('source_name', '-') or '-',
            move.get('move_date', '-') or '-',
        )

    console.print(table)
    return pending


def display_move_details(move: dict):
    """Display detailed information about a single move."""
    details = f"""
[bold cyan]Banker:[/bold cyan] {move['banker_name']}

[bold]From:[/bold]
  Firm: {move.get('from_firm', 'N/A') or 'N/A'}
  Title: {move.get('from_title', 'N/A') or 'N/A'}
  Group: {move.get('from_group', 'N/A') or 'N/A'}

[bold]To:[/bold]
  Firm: {move.get('to_firm', 'N/A')}
  Title: {move.get('to_title', 'N/A') or 'N/A'}
  Group: {move.get('to_group', 'N/A') or 'N/A'}

[bold]Move Date:[/bold] {move.get('move_date', 'N/A') or 'N/A'}

[bold]Source:[/bold]
  Name: {move.get('source_name', 'N/A') or 'N/A'}
  URL: {move.get('source_url', 'N/A') or 'N/A'}

[bold]Headline:[/bold]
{move.get('headline', 'N/A') or 'N/A'}

[bold]Created:[/bold] {move.get('created_at', 'N/A')}
"""

    # Check if we have existing info on this banker
    existing = search_bankers(move['banker_name'])
    if existing:
        details += "\n[bold yellow]Existing Records Found:[/bold yellow]\n"
        for banker in existing:
            details += f"  - {banker['name']}"
            if banker.get('current_firm'):
                details += f" (Currently: {banker['current_title']} @ {banker['current_firm']})"
            details += "\n"

    console.print(Panel(details, title=f"Move Details - ID #{move['id']}", expand=False))


def review_move(move_id: int) -> Optional[str]:
    """Review a single move and return the action taken."""
    pending = get_pending_approvals("pending")
    move = next((m for m in pending if m['id'] == move_id), None)

    if not move:
        console.print(f"[red]Move ID {move_id} not found or already reviewed.[/red]")
        return None

    display_move_details(move)

    console.print("\n[bold]Actions:[/bold]")
    console.print("  [green]a[/green] - Approve this move")
    console.print("  [red]r[/red] - Reject this move")
    console.print("  [yellow]e[/yellow] - Edit before approving")
    console.print("  [blue]s[/blue] - Skip for now")
    console.print("  [dim]q[/dim] - Quit review")

    action = Prompt.ask(
        "Choose action",
        choices=["a", "r", "e", "s", "q"],
        default="s"
    )

    if action == "a":
        notes = Prompt.ask("Add reviewer notes (optional)", default="")
        if approve_move(move_id, notes if notes else None):
            console.print(f"[green]Move #{move_id} approved and added to database.[/green]")
            return "approved"
        else:
            console.print(f"[red]Failed to approve move #{move_id}.[/red]")
            return None

    elif action == "r":
        notes = Prompt.ask("Reason for rejection (optional)", default="")
        if reject_move(move_id, notes if notes else None):
            console.print(f"[red]Move #{move_id} rejected.[/red]")
            return "rejected"
        else:
            console.print(f"[red]Failed to reject move #{move_id}.[/red]")
            return None

    elif action == "e":
        # Allow editing before approval
        edited_move = edit_move_details(move)
        if edited_move:
            notes = Prompt.ask("Add reviewer notes (optional)", default="")
            if approve_move(move_id, notes if notes else None):
                console.print(f"[green]Move #{move_id} approved with edits.[/green]")
                return "approved"
        return None

    elif action == "s":
        console.print(f"[yellow]Skipped move #{move_id}.[/yellow]")
        return "skipped"

    elif action == "q":
        return "quit"

    return None


def edit_move_details(move: dict) -> Optional[dict]:
    """Allow user to edit move details before approval."""
    console.print("\n[bold]Edit Move Details[/bold] (press Enter to keep current value)")

    # Note: This edits the pending_approvals record in place
    # In a more sophisticated system, you'd update the database
    from .database import get_connection

    banker_name = Prompt.ask("Banker Name", default=move['banker_name'])
    from_firm = Prompt.ask("From Firm", default=move.get('from_firm', '') or '')
    to_firm = Prompt.ask("To Firm", default=move.get('to_firm', ''))
    from_title = Prompt.ask("From Title", default=move.get('from_title', '') or '')
    to_title = Prompt.ask("To Title", default=move.get('to_title', '') or '')
    from_group = Prompt.ask("From Group", default=move.get('from_group', '') or '')
    to_group = Prompt.ask("To Group", default=move.get('to_group', '') or '')
    move_date = Prompt.ask("Move Date (YYYY-MM-DD)", default=move.get('move_date', '') or '')

    # Update the database
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE pending_approvals
        SET banker_name = ?,
            from_firm = ?,
            to_firm = ?,
            from_title = ?,
            to_title = ?,
            from_group = ?,
            to_group = ?,
            move_date = ?
        WHERE id = ?
    """, (banker_name, from_firm or None, to_firm, from_title or None,
          to_title or None, from_group or None, to_group or None,
          move_date or None, move['id']))
    conn.commit()
    conn.close()

    console.print("[green]Move details updated.[/green]")
    return move


def interactive_review():
    """Run an interactive review session for all pending moves."""
    console.print(Panel.fit(
        "[bold]Investment Banking Move Approval System[/bold]\n"
        "Review and approve banker career moves",
        title="IBX Approval Workflow"
    ))

    while True:
        pending = display_pending_moves()

        if not pending:
            break

        console.print("\n[bold]Options:[/bold]")
        console.print("  Enter a move ID to review")
        console.print("  [green]all[/green] - Review all pending moves sequentially")
        console.print("  [yellow]refresh[/yellow] - Refresh the list")
        console.print("  [red]quit[/red] - Exit review")

        choice = Prompt.ask("\nChoice", default="quit")

        if choice.lower() == "quit" or choice.lower() == "q":
            break
        elif choice.lower() == "refresh" or choice.lower() == "r":
            continue
        elif choice.lower() == "all":
            for move in pending:
                result = review_move(move['id'])
                if result == "quit":
                    break
                console.print("-" * 40)
        else:
            try:
                move_id = int(choice)
                review_move(move_id)
            except ValueError:
                console.print("[red]Invalid choice. Enter a move ID or a command.[/red]")

    console.print("\n[bold]Review session ended.[/bold]")


def batch_approve(move_ids: list[int], notes: Optional[str] = None) -> dict:
    """Approve multiple moves at once."""
    results = {"approved": [], "failed": []}
    for move_id in move_ids:
        if approve_move(move_id, notes):
            results["approved"].append(move_id)
        else:
            results["failed"].append(move_id)
    return results


def batch_reject(move_ids: list[int], notes: Optional[str] = None) -> dict:
    """Reject multiple moves at once."""
    results = {"rejected": [], "failed": []}
    for move_id in move_ids:
        if reject_move(move_id, notes):
            results["rejected"].append(move_id)
        else:
            results["failed"].append(move_id)
    return results


if __name__ == "__main__":
    interactive_review()
