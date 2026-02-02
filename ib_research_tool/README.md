# Investment Banking Research Tool (IBX)

A CLI tool for tracking investment banking personnel moves. Research banker career transitions from news sources, review them for approval, and maintain a database of banker movements.

## Features

- **Automated Research**: Scan RSS feeds and news sources for banker moves
- **Approval Workflow**: Review and approve/reject detected moves before adding to database
- **Manual Entry**: Add moves manually when you discover them
- **Career History**: Track complete career histories for bankers
- **Search**: Find bankers and their current positions
- **SQLite Database**: Local database storage (ibx.db)

## Installation

```bash
cd ib_research_tool
pip install -e .
```

Or install dependencies directly:

```bash
pip install -r requirements.txt
```

## Quick Start

1. **Initialize the database**:
   ```bash
   python -m src.cli init
   # or if installed:
   ibx init
   ```

2. **Run research to find banker moves**:
   ```bash
   python -m src.cli research --submit
   ```

3. **Review and approve pending moves**:
   ```bash
   python -m src.cli review
   ```

4. **Manually add a move**:
   ```bash
   python -m src.cli add
   ```

## Commands

| Command | Description |
|---------|-------------|
| `ibx init` | Initialize the database |
| `ibx research` | Run research for banker moves |
| `ibx research --submit` | Research and submit findings for approval |
| `ibx add` | Manually add a banker move |
| `ibx review` | Interactive review of pending moves |
| `ibx review --id <ID>` | Review specific move by ID |
| `ibx pending` | List all pending approvals |
| `ibx recent` | Show recently approved moves |
| `ibx search <name>` | Search for a banker by name |
| `ibx history <name>` | Show a banker's career history |
| `ibx stats` | Show database statistics |

## Approval Workflow

The tool implements a review workflow to ensure data quality:

1. **Research Phase**: The tool scans news sources for potential banker moves
2. **Pending Queue**: Detected moves are added to a pending queue
3. **Review Phase**: You review each move and can:
   - **Approve**: Add the move to your database
   - **Reject**: Discard the move
   - **Edit**: Modify details before approving
   - **Skip**: Leave for later review
4. **Database Update**: Approved moves are added to the IBX database

## Database Schema

The tool uses SQLite with the following main tables:

- **bankers**: Banker profiles (name, LinkedIn, contact info)
- **firms**: Investment banks and financial institutions
- **positions**: Banker positions/roles at firms
- **moves**: Career transitions (with source attribution)
- **pending_approvals**: Moves awaiting review

## Configuration

The database is stored at `data/ibx.db` within the tool directory.

## Extending Research Sources

To add new news sources, modify `src/researcher.py`:

1. Add RSS feeds to the `feeds` list in `fetch_rss_feeds()`
2. Implement API integrations in `_search_news_api()`
3. Add new detection patterns in `_parse_personnel_move()`

## License

MIT License
