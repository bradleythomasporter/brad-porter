"""
Main CLI interface for the Investment Banking Research Tool.
"""

import argparse
import sys
from datetime import datetime

from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from .database import (
    init_database,
    get_pending_approvals,
    get_recent_moves,
    search_bankers,
    get_banker_history,
    add_pending_approval,
)
from .researcher import run_research, submit_moves_for_approval, IBResearcher
from .approval import interactive_review, display_pending_moves


console = Console()


def cmd_init(args):
    """Initialize the database."""
    console.print("[bold]Initializing IBX database...[/bold]")
    init_database()
    console.print("[green]Database initialized successfully![/green]")


def cmd_research(args):
    """Run research to find new banker moves."""
    console.print(Panel.fit(
        "[bold]Running Investment Banking Research[/bold]\n"
        "Scanning news sources for banker moves...",
        title="IB Research Tool"
    ))

    moves = run_research()

    if not moves:
        console.print("[yellow]No new banker moves detected.[/yellow]")
        return

    console.print(f"\n[green]Found {len(moves)} potential banker move(s)![/green]\n")

    # Display found moves
    table = Table(title="Detected Moves", show_header=True, header_style="bold magenta")
    table.add_column("#", style="dim")
    table.add_column("Banker Name", style="green")
    table.add_column("To Firm", style="blue")
    table.add_column("Title", style="yellow")
    table.add_column("Source")

    for i, move in enumerate(moves, 1):
        table.add_row(
            str(i),
            move.banker_name,
            move.to_firm,
            move.to_title or "-",
            move.source_name or "-"
        )

    console.print(table)

    if args.submit:
        console.print("\n[bold]Submitting moves for approval...[/bold]")
        approval_ids = submit_moves_for_approval(moves)
        console.print(f"[green]Submitted {len(approval_ids)} move(s) for approval.[/green]")
        console.print("Run 'ibx review' to review and approve these moves.")
    else:
        console.print("\n[dim]Use --submit flag to add these to pending approvals.[/dim]")


def cmd_add(args):
    """Manually add a banker move for approval."""
    console.print("[bold]Add Banker Move[/bold]\n")

    # Get required information
    from rich.prompt import Prompt

    banker_name = args.name or Prompt.ask("Banker Name")
    to_firm = args.to_firm or Prompt.ask("To Firm")
    to_title = args.title or Prompt.ask("Title")

    # Optional information
    from_firm = args.from_firm or Prompt.ask("From Firm (optional)", default="")
    from_title = Prompt.ask("From Title (optional)", default="")
    to_group = Prompt.ask("Group/Division (optional)", default="")
    move_date = Prompt.ask("Move Date YYYY-MM-DD (optional)", default="")
    source_url = Prompt.ask("Source URL (optional)", default="")
    notes = Prompt.ask("Notes (optional)", default="")

    # Add to pending approvals
    approval_id = add_pending_approval(
        banker_name=banker_name,
        to_firm=to_firm,
        to_title=to_title,
        from_firm=from_firm or None,
        from_title=from_title or None,
        to_group=to_group or None,
        move_date=move_date or None,
        source_url=source_url or None,
        source_name="Manual Entry",
        headline=notes or None,
    )

    console.print(f"\n[green]Move added to pending approvals (ID: {approval_id})[/green]")
    console.print("Run 'ibx review' to approve this move.")


def cmd_review(args):
    """Review and approve pending moves."""
    if args.id:
        # Review specific move
        from .approval import review_move
        review_move(args.id)
    else:
        # Interactive review session
        interactive_review()


def cmd_pending(args):
    """Show all pending moves."""
    display_pending_moves()


def cmd_recent(args):
    """Show recent approved moves."""
    limit = args.limit or 20
    moves = get_recent_moves(limit)

    if not moves:
        console.print("[yellow]No approved moves in the database.[/yellow]")
        return

    table = Table(title="Recent Approved Moves", show_header=True, header_style="bold magenta")
    table.add_column("Date", style="dim")
    table.add_column("Banker", style="green")
    table.add_column("From", style="red")
    table.add_column("To", style="blue")
    table.add_column("Title", style="yellow")

    for move in moves:
        from_info = move.get('from_firm_name', '-') or '-'
        table.add_row(
            move.get('move_date', '-') or '-',
            move['banker_name'],
            from_info,
            move['to_firm_name'],
            move.get('to_title', '-') or '-',
        )

    console.print(table)


def cmd_search(args):
    """Search for a banker in the database."""
    query = args.query
    results = search_bankers(query)

    if not results:
        console.print(f"[yellow]No bankers found matching '{query}'[/yellow]")
        return

    table = Table(title=f"Search Results for '{query}'", show_header=True, header_style="bold magenta")
    table.add_column("ID", style="dim")
    table.add_column("Name", style="green")
    table.add_column("Current Firm", style="blue")
    table.add_column("Current Title", style="yellow")

    for banker in results:
        table.add_row(
            str(banker['id']),
            banker['name'],
            banker.get('current_firm', '-') or '-',
            banker.get('current_title', '-') or '-',
        )

    console.print(table)


def cmd_history(args):
    """Show a banker's career history."""
    banker = get_banker_history(args.name)

    if not banker:
        console.print(f"[yellow]No banker found matching '{args.name}'[/yellow]")
        return

    console.print(Panel(
        f"[bold]{banker['name']}[/bold]",
        title="Banker Profile"
    ))

    if banker.get('positions'):
        console.print("\n[bold]Positions:[/bold]")
        for pos in banker['positions']:
            current = " [green](Current)[/green]" if pos['is_current'] else ""
            dates = f"{pos.get('start_date', '?')} - {pos.get('end_date', 'Present')}"
            console.print(f"  {pos['title']} @ {pos['firm_name']}{current}")
            console.print(f"    [dim]{dates}[/dim]")
            if pos.get('group_name'):
                console.print(f"    [dim]Group: {pos['group_name']}[/dim]")

    if banker.get('moves'):
        console.print("\n[bold]Career Moves:[/bold]")
        for move in banker['moves']:
            from_info = move.get('from_firm_name', 'Unknown')
            console.print(f"  {move.get('move_date', 'Unknown date')}: {from_info} -> {move['to_firm_name']}")
            console.print(f"    [dim]{move.get('from_title', '?')} -> {move.get('to_title', '?')}[/dim]")


def cmd_stats(args):
    """Show database statistics."""
    from .database import get_connection

    conn = get_connection()
    cursor = conn.cursor()

    # Get counts
    cursor.execute("SELECT COUNT(*) FROM bankers")
    banker_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM firms")
    firm_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM moves WHERE status = 'approved'")
    move_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM pending_approvals WHERE status = 'pending'")
    pending_count = cursor.fetchone()[0]

    conn.close()

    console.print(Panel.fit(
        f"""
[bold]IBX Database Statistics[/bold]

Bankers:          {banker_count}
Firms:            {firm_count}
Approved Moves:   {move_count}
Pending Reviews:  {pending_count}
        """.strip(),
        title="Statistics"
    ))


def main():
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        prog="ibx",
        description="Investment Banking Research Tool - Track banker career moves"
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Init command
    init_parser = subparsers.add_parser("init", help="Initialize the database")
    init_parser.set_defaults(func=cmd_init)

    # Research command
    research_parser = subparsers.add_parser("research", help="Run research for banker moves")
    research_parser.add_argument("--submit", action="store_true",
                                 help="Submit found moves for approval")
    research_parser.set_defaults(func=cmd_research)

    # Add command
    add_parser = subparsers.add_parser("add", help="Manually add a banker move")
    add_parser.add_argument("--name", "-n", help="Banker name")
    add_parser.add_argument("--to-firm", "-t", help="Destination firm")
    add_parser.add_argument("--from-firm", "-f", help="Source firm")
    add_parser.add_argument("--title", help="New title")
    add_parser.set_defaults(func=cmd_add)

    # Review command
    review_parser = subparsers.add_parser("review", help="Review pending moves")
    review_parser.add_argument("--id", type=int, help="Review specific move ID")
    review_parser.set_defaults(func=cmd_review)

    # Pending command
    pending_parser = subparsers.add_parser("pending", help="Show pending moves")
    pending_parser.set_defaults(func=cmd_pending)

    # Recent command
    recent_parser = subparsers.add_parser("recent", help="Show recent approved moves")
    recent_parser.add_argument("--limit", "-l", type=int, default=20,
                               help="Number of moves to show")
    recent_parser.set_defaults(func=cmd_recent)

    # Search command
    search_parser = subparsers.add_parser("search", help="Search for a banker")
    search_parser.add_argument("query", help="Search query (banker name)")
    search_parser.set_defaults(func=cmd_search)

    # History command
    history_parser = subparsers.add_parser("history", help="Show banker's career history")
    history_parser.add_argument("name", help="Banker name")
    history_parser.set_defaults(func=cmd_history)

    # Stats command
    stats_parser = subparsers.add_parser("stats", help="Show database statistics")
    stats_parser.set_defaults(func=cmd_stats)

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
