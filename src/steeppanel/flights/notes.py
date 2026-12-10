"""File administrative notes against an immutable tasting dossier."""

from ..cups import integer, key


class Notes:
    def __init__(self,book):
        self.book,self.db = book,book.db
        self.db.execute('''CREATE TABLE IF NOT EXISTS room_notes (serial INTEGER PRIMARY KEY AUTOINCREMENT,
              flight TEXT NOT NULL, cue TEXT NOT NULL, author TEXT NOT NULL, text TEXT NOT NULL,
              dossier TEXT NOT NULL, UNIQUE(flight,cue))''')

    def write(self,flight,cue,author,text):
        cue,author = key(cue,'note key'),key(author,'note author')
        digest = self.book.meta(flight)['digest']
        if not isinstance(text,str) or not 1<=len(text.strip())<=700:
            raise ValueError('note must contain 1–700 characters')
        with self.db:
            selected = self.db.execute('INSERT OR IGNORE INTO room_notes(flight,cue,author,text,dossier) VALUES(?,?,?,?,?)',
                                       (flight,cue,author,text.strip(),digest))
            existing = self.read(flight,cue)
            if (existing['author'],existing['text'],existing['digest'])!=(author,text.strip(),digest):
                raise ValueError('note already contains different text')
        return existing | dict(created=bool(selected.rowcount))

    def read(self,flight,cue):
        serial = self.db.execute('SELECT serial,author,text,dossier FROM room_notes WHERE flight=? AND cue=?',
                                 (flight,cue)).fetchone()
        if serial is None:
            raise ValueError('unknown flight note')
        return dict(flight=flight,note=cue,position=serial[0],author=serial[1],text=serial[2],digest=serial[3])

    def after(self,flight,cursor=0,limit=100):
        flight = self.book.meta(flight)['flight']
        cursor = integer(cursor,'note cursor',0,2**31-1)
        limit = integer(limit,'note page size',1,250)
        before = self.db.execute('SELECT cue FROM room_notes WHERE flight=? AND serial>? ORDER BY serial LIMIT ?',
                                 (flight,cursor,limit))
        reports = [self.read(flight,tag) for (tag,) in before]
        return dict(flight=flight,cursor=reports[-1]['position'] if reports else cursor,notes=reports)

    def author_summary(self,flight):
        self.book.meta(flight)
        query = '''SELECT author,COUNT(*),MIN(serial),MAX(serial) FROM room_notes WHERE flight=?
                   GROUP BY author ORDER BY author'''
        return [dict(author=author,notes=count,first=start,last=stop)
                for author,count,start,stop in self.db.execute(query,(flight,))]
