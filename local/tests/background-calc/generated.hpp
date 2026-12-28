// Test-only layouts. Generate initial bytes before touching the filesystem.
Plan generated(int layout) {
    Plan p;
    int factor=2;
    int dependent=1;
    switch(layout) {
    case 0: p.edit={"Private",0,0,7,19}; p.region={2,1}; break;
    case 1: p.edit={"Ledger",2,1,-8,0}; p.region={4,3}; factor=3; dependent=8; break;
    case 2: p.edit={"Totals",15,15,52,-41}; p.region={16,16}; factor=7; dependent=0; break;
    default: throw std::runtime_error("unknown layout");
    }
    const auto& e=p.edit;
    auto ref=string(1,char('A'+e.column))+std::to_string(e.row+1);
    auto suffix="*"+std::to_string(factor);
    std::ostringstream xml;
    xml<<R"(<?xml version="1.0" encoding="UTF-8"?>
<office:document xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"
 xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"
 xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"
 office:mimetype="application/vnd.oasis.opendocument.spreadsheet" office:version="1.2">
<office:body><office:spreadsheet><table:table table:name=")"<<e.sheet<<"\">";
    for(int y=0;y<p.region.rows;++y) {
        xml<<"<table:table-row>";
        for(int x=0;x<p.region.columns;++x) {
            int j=y*p.region.columns+x;
            Expected c{1000+j,1000+j,{}};
            xml<<"<table:table-cell ";
            if(x==e.column && y==e.row) c={e.before,e.after,{}};
            if(j==dependent) {
                c={e.before*factor,e.after*factor,"="+ref+suffix};
                xml<<"table:formula=\"of:=[."<<ref<<"]"<<suffix<<"\" ";
            }
            xml<<"office:value-type=\"float\" office:value=\""<<c.before<<"\"/>";
            p.cells.push_back(c);
        }
        xml<<"</table:table-row>";
    }
    xml<<"</table:table></office:spreadsheet></office:body></office:document>";
    p.original=xml.str();
    return p;
}
