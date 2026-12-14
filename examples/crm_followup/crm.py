"""SQLite sandbox. Store workflow state only. No CRM credentials or network calls."""
from contextlib import contextmanager, closing
import sqlite3


def policy(full, agent):
    if full not in ("open", "none") or agent not in ("open", "none"):
        raise ValueError("Invalid prediction")
    if full != agent:
        return "review"
    return "draft" if full == "open" else "skip"


class Outdated(Exception):
    """The dialogue changed or the latest revision was withdrawn."""


class Conflict(Exception):
    """An existing decision cannot be silently replaced."""


class Inbox:
    """One follow-up per thread, local only. Thread IDs are opaque and tenant scoped."""
    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS followup (
                tenant TEXT, thread TEXT, revision INTEGER NOT NULL,
                state TEXT NOT NULL, suggested TEXT,
                PRIMARY KEY(tenant,thread))""")

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path,timeout=10)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def row(db, tenant, thread):
        if not all(isinstance(s,str) and s.strip() == s and s for s in (tenant,thread)):
            raise ValueError("Expected opaque tenant and thread IDs")
        return db.execute("""SELECT revision,state,suggested FROM followup
                             WHERE tenant=? AND thread=?""",(tenant,thread)).fetchone()

    @staticmethod
    def check_version(revision):
        if type(revision) is not int or revision < 1:
            raise ValueError("Expected a positive integer revision")

    def observe(self, tenant, thread, revision, *, withdrawn=False):
        """Trusted application event. A later message supersedes any previous state."""
        self.check_version(revision)
        if type(withdrawn) is not bool:
            raise ValueError("Expected an explicit withdrawal flag")
        with self.transaction() as db:
            row = self.row(db,tenant,thread)
            if row:
                if revision < row[0]:
                    raise Outdated
                if revision == row[0]:
                    if (row[1] == "withdrawn") != withdrawn:
                        raise Conflict
                    return row[1]
            state = "withdrawn" if withdrawn else "waiting"
            db.execute("""INSERT INTO followup VALUES(?,?,?,?,NULL)
                ON CONFLICT(tenant,thread) DO UPDATE SET revision=excluded.revision,
                state=excluded.state, suggested=NULL""", (tenant,thread,revision,state))
            return state

    def change(self, tenant, thread, revision, *, suggestion=None, decision=None):
        self.check_version(revision)
        if not ((suggestion in ("draft","skip","review") and decision is None)
                or (decision in ("approved","rejected") and suggestion is None)):
            raise ValueError("Choose exactly one transition")
        with self.transaction() as db:
            row = self.row(db,tenant,thread)
            if not row or revision != row[0] or row[1] == "withdrawn":
                raise Outdated
            _, current, previous = row
            if suggestion:
                if previous == suggestion:
                    return current
                if current != "waiting":
                    raise Conflict
                state = suggestion
            else:
                if current == decision:
                    return current
                if current not in ("draft","review"):
                    raise Conflict
                state = decision
            db.execute("""UPDATE followup SET state=?,suggested=?
                          WHERE tenant=? AND thread=? AND revision=?""",
                       (state, suggestion or previous, tenant, thread, revision))
            return state

    def propose(self, tenant, thread, revision, full, agent):
        return self.change(tenant,thread,revision,suggestion=policy(full,agent))

    def human(self, tenant, thread, revision, *, approve):
        """Trusted UI action. The host must authenticate and authorise the operator."""
        if type(approve) is not bool:
            raise ValueError("Require an explicit decision")
        return self.change(tenant,thread,revision,decision="approved" if approve else "rejected")

    def status(self, tenant, thread):
        with self.transaction() as db:
            row = self.row(db,tenant,thread)
            return row[:2] if row else None


if __name__ == "__main__":
    from pathlib import Path
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as work:
        inbox = Inbox(Path(work)/"crm.sqlite")
        print(inbox.observe("A","T1",1))
        print(inbox.propose("A","T1",1,"open","open"))
        print(inbox.observe("A","T1",2,withdrawn=True))
        try:
            inbox.human("A","T1",1,approve=True)
        except Outdated:
            print("Blocked approval of an old draft",inbox.status("A","T1"))
