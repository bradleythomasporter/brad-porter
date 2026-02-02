"""
Database module for the IBX (Investment Banking) database.
Handles all database operations for tracking banker moves.
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional


DATABASE_PATH = Path(__file__).parent.parent / "data" / "ibx.db"


def get_connection() -> sqlite3.Connection:
    """Get a database connection with row factory enabled."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize the database schema."""
    conn = get_connection()
    cursor = conn.cursor()

    # Bankers table - stores information about investment banking professionals
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS bankers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            linkedin_url TEXT,
            email TEXT,
            phone TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Firms table - stores investment banks and financial institutions
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS firms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            type TEXT,  -- e.g., 'bulge_bracket', 'elite_boutique', 'middle_market', 'regional'
            headquarters TEXT,
            website TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Positions table - tracks banker positions/roles
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            banker_id INTEGER NOT NULL,
            firm_id INTEGER NOT NULL,
            title TEXT NOT NULL,  -- e.g., 'Managing Director', 'Vice President', 'Associate'
            group_name TEXT,  -- e.g., 'M&A', 'TMT', 'Healthcare', 'Leveraged Finance'
            location TEXT,
            start_date DATE,
            end_date DATE,  -- NULL if current position
            is_current BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (banker_id) REFERENCES bankers(id),
            FOREIGN KEY (firm_id) REFERENCES firms(id)
        )
    """)

    # Moves table - tracks specific career moves/transitions
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS moves (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            banker_id INTEGER NOT NULL,
            from_firm_id INTEGER,
            to_firm_id INTEGER NOT NULL,
            from_title TEXT,
            to_title TEXT NOT NULL,
            from_group TEXT,
            to_group TEXT,
            move_date DATE,
            source_url TEXT,
            source_name TEXT,
            headline TEXT,
            notes TEXT,
            status TEXT DEFAULT 'approved',  -- 'approved', 'pending', 'rejected'
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            approved_at TIMESTAMP,
            FOREIGN KEY (banker_id) REFERENCES bankers(id),
            FOREIGN KEY (from_firm_id) REFERENCES firms(id),
            FOREIGN KEY (to_firm_id) REFERENCES firms(id)
        )
    """)

    # Pending approvals table - stores research findings awaiting approval
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pending_approvals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            banker_name TEXT NOT NULL,
            from_firm TEXT,
            to_firm TEXT NOT NULL,
            from_title TEXT,
            to_title TEXT,
            from_group TEXT,
            to_group TEXT,
            move_date DATE,
            source_url TEXT,
            source_name TEXT,
            headline TEXT,
            raw_data TEXT,  -- JSON blob of original scraped data
            status TEXT DEFAULT 'pending',  -- 'pending', 'approved', 'rejected'
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            reviewed_at TIMESTAMP,
            reviewer_notes TEXT
        )
    """)

    # Create indexes for common queries
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_bankers_name ON bankers(name)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_positions_banker ON positions(banker_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_positions_current ON positions(is_current)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_moves_banker ON moves(banker_id)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_moves_date ON moves(move_date)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_pending_status ON pending_approvals(status)")

    conn.commit()
    conn.close()
    print(f"Database initialized at: {DATABASE_PATH}")


def add_pending_approval(
    banker_name: str,
    to_firm: str,
    to_title: str,
    from_firm: Optional[str] = None,
    from_title: Optional[str] = None,
    from_group: Optional[str] = None,
    to_group: Optional[str] = None,
    move_date: Optional[str] = None,
    source_url: Optional[str] = None,
    source_name: Optional[str] = None,
    headline: Optional[str] = None,
    raw_data: Optional[str] = None
) -> int:
    """Add a new pending approval for review."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO pending_approvals
        (banker_name, from_firm, to_firm, from_title, to_title, from_group, to_group,
         move_date, source_url, source_name, headline, raw_data)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (banker_name, from_firm, to_firm, from_title, to_title, from_group, to_group,
          move_date, source_url, source_name, headline, raw_data))

    approval_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return approval_id


def get_pending_approvals(status: str = "pending") -> list:
    """Get all pending approvals with a given status."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT * FROM pending_approvals
        WHERE status = ?
        ORDER BY created_at DESC
    """, (status,))
    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return results


def approve_move(approval_id: int, reviewer_notes: Optional[str] = None) -> bool:
    """Approve a pending move and add it to the main database."""
    conn = get_connection()
    cursor = conn.cursor()

    # Get the pending approval
    cursor.execute("SELECT * FROM pending_approvals WHERE id = ?", (approval_id,))
    approval = cursor.fetchone()

    if not approval:
        conn.close()
        return False

    approval = dict(approval)

    # Find or create banker
    cursor.execute("SELECT id FROM bankers WHERE name = ?", (approval['banker_name'],))
    banker = cursor.fetchone()
    if banker:
        banker_id = banker['id']
    else:
        cursor.execute("INSERT INTO bankers (name) VALUES (?)", (approval['banker_name'],))
        banker_id = cursor.lastrowid

    # Find or create firms
    from_firm_id = None
    if approval['from_firm']:
        cursor.execute("SELECT id FROM firms WHERE name = ?", (approval['from_firm'],))
        firm = cursor.fetchone()
        if firm:
            from_firm_id = firm['id']
        else:
            cursor.execute("INSERT INTO firms (name) VALUES (?)", (approval['from_firm'],))
            from_firm_id = cursor.lastrowid

    cursor.execute("SELECT id FROM firms WHERE name = ?", (approval['to_firm'],))
    firm = cursor.fetchone()
    if firm:
        to_firm_id = firm['id']
    else:
        cursor.execute("INSERT INTO firms (name) VALUES (?)", (approval['to_firm'],))
        to_firm_id = cursor.lastrowid

    # Update previous positions to not current
    cursor.execute("""
        UPDATE positions SET is_current = 0, end_date = ?
        WHERE banker_id = ? AND is_current = 1
    """, (approval['move_date'] or datetime.now().date().isoformat(), banker_id))

    # Add new position
    cursor.execute("""
        INSERT INTO positions (banker_id, firm_id, title, group_name, is_current, start_date)
        VALUES (?, ?, ?, ?, 1, ?)
    """, (banker_id, to_firm_id, approval['to_title'], approval['to_group'],
          approval['move_date'] or datetime.now().date().isoformat()))

    # Add the move record
    cursor.execute("""
        INSERT INTO moves
        (banker_id, from_firm_id, to_firm_id, from_title, to_title, from_group, to_group,
         move_date, source_url, source_name, headline, status, approved_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', CURRENT_TIMESTAMP)
    """, (banker_id, from_firm_id, to_firm_id, approval['from_title'], approval['to_title'],
          approval['from_group'], approval['to_group'], approval['move_date'],
          approval['source_url'], approval['source_name'], approval['headline']))

    # Update the pending approval status
    cursor.execute("""
        UPDATE pending_approvals
        SET status = 'approved', reviewed_at = CURRENT_TIMESTAMP, reviewer_notes = ?
        WHERE id = ?
    """, (reviewer_notes, approval_id))

    conn.commit()
    conn.close()
    return True


def reject_move(approval_id: int, reviewer_notes: Optional[str] = None) -> bool:
    """Reject a pending move."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE pending_approvals
        SET status = 'rejected', reviewed_at = CURRENT_TIMESTAMP, reviewer_notes = ?
        WHERE id = ?
    """, (reviewer_notes, approval_id))

    affected = cursor.rowcount
    conn.commit()
    conn.close()
    return affected > 0


def get_banker_history(banker_name: str) -> dict:
    """Get a banker's full history of positions and moves."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM bankers WHERE name LIKE ?", (f"%{banker_name}%",))
    banker = cursor.fetchone()

    if not banker:
        conn.close()
        return None

    banker = dict(banker)

    # Get positions
    cursor.execute("""
        SELECT p.*, f.name as firm_name
        FROM positions p
        JOIN firms f ON p.firm_id = f.id
        WHERE p.banker_id = ?
        ORDER BY p.start_date DESC
    """, (banker['id'],))
    banker['positions'] = [dict(row) for row in cursor.fetchall()]

    # Get moves
    cursor.execute("""
        SELECT m.*,
               ff.name as from_firm_name,
               tf.name as to_firm_name
        FROM moves m
        LEFT JOIN firms ff ON m.from_firm_id = ff.id
        JOIN firms tf ON m.to_firm_id = tf.id
        WHERE m.banker_id = ?
        ORDER BY m.move_date DESC
    """, (banker['id'],))
    banker['moves'] = [dict(row) for row in cursor.fetchall()]

    conn.close()
    return banker


def search_bankers(query: str) -> list:
    """Search for bankers by name."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT b.*,
               (SELECT f.name FROM positions p
                JOIN firms f ON p.firm_id = f.id
                WHERE p.banker_id = b.id AND p.is_current = 1
                LIMIT 1) as current_firm,
               (SELECT p.title FROM positions p
                WHERE p.banker_id = b.id AND p.is_current = 1
                LIMIT 1) as current_title
        FROM bankers b
        WHERE b.name LIKE ?
        ORDER BY b.name
    """, (f"%{query}%",))

    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return results


def get_recent_moves(limit: int = 50) -> list:
    """Get the most recent approved moves."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT m.*,
               b.name as banker_name,
               ff.name as from_firm_name,
               tf.name as to_firm_name
        FROM moves m
        JOIN bankers b ON m.banker_id = b.id
        LEFT JOIN firms ff ON m.from_firm_id = ff.id
        JOIN firms tf ON m.to_firm_id = tf.id
        WHERE m.status = 'approved'
        ORDER BY m.move_date DESC, m.created_at DESC
        LIMIT ?
    """, (limit,))

    results = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return results


if __name__ == "__main__":
    init_database()
