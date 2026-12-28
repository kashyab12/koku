/^void exercise/ {print "#include \"../pluma-native-paired/bridge.inc\""; sub("keys\\)","keys,bool foreground)")}
/^#if GUEST/ {skip=1; print "            auto bind=foreground?c.bindForeground(e.app.pid,title):c.bind(e.app.pid,title);"}
skip {if(/^#endif/)skip=0; next}
/^    for .*ch:keys/ {print "    auto start=Clock::now();"}
/if \(bound!=title/ {print "        stage(\"bind \"+key);"}
/if \(title==e.clean/ {print "        stage(\"observe \"+key);"}
/if \(!GUEST/ {sub("!GUEST","!foreground")}
/e.audit\(title/ {print ++audit==1?"        stage(\"before \"+key);":"        stage(\"after \"+key);"}
/auto r=c.run/ {print "        stage(\"send \"+key);"}
/unexpected receipt/ {sub("r.status==want","(r.cause==0) and r.status==want")}
/^    check\(c.close/ {print "    elapsed(start); stage(\"close\");"}
/argc==2/ {sub("argc==2","argc==4")}
/std::string keys="zq"/ {print "    std::string keys,arm=argv[2],plan=argv[3];";next}
/check\(atspi_init/ {print "    check((arm==\"native\" || arm==\"cua\") && (keys==plan || (arm==\"native\" && (plan==\"x\" || plan==\"zq\")) || (arm==\"cua\" && plan==\"z\")),\"plan\"); stage(\"launch\");"}
/exercise\(editor/ {print "        stage(\"startup\");\n        try {\n            if(arm==\"native\") exercise(editor,expected,plan,plan!=\"x\");\n            else compare(editor,expected,plan);\n        } catch (...) { diagnostic(editor); throw; }\n        stage(\"stop editor\");";next}
/Editor reopened/ {print "    stage(\"reopen\");"}
/system\("scrot/ {print "    stage(\"screenshot\");"}
{print}
