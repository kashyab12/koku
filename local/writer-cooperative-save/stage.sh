set -eu
id=$1
h=local/writer-cooperative-save
b=local/writer-logical-boundaries
sh "$b/stage.sh" "$id"
COPYFILE_DISABLE=1 tar -cf - "$h"/*.py "$h/plan.json" "$h/session.sh" | docker exec -i "$id" tar xf -
docker exec "$id" sh -ec '
cd local/writer-logical-boundaries
sed -i "
 s/def identity(desk, url):/def identity(desk, url, dirty=False):/
 s/and not m.isModified()/and m.isModified() == dirty and not m.isReadonly()/
 s/def verify(self, active):/def verify(self, active, dirty=False):/
 s/identity(self.desk, self.url)/identity(self.desk, self.url, dirty)/
 s/def paragraphs(self, active):/def paragraphs(self, active, dirty, offset):/
 s/self.verify(active)/self.verify(active, dirty)/
 s/check(text.compareRegionStarts(cursor, p.Start)/start = text.createTextCursorByRange(p.Start)\n                check(start.goRight(offset, False) and text.compareRegionStarts(cursor, start)/
 s/def read(b, active):/def read(b, active, dirty=False, offset=0):/
 s/b.paragraphs(active)/b.paragraphs(active, dirty, offset)/g
 s/b.verify(active)/b.verify(active, dirty)/g
 s/second, after, active)/second, after, active, offset)/
 s/for n in first\[.nodes.\]\]/for n in first[\"nodes\"]], (first[\"doc\"], first[\"nodes\"][0][\"id\"])/
" observe.py
sed -i "s/after, active):/after, active, offset):/;s/caret\\\"] == 0/caret\\\"] == offset/" compare.py
'
