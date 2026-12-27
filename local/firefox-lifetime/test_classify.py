from classify import classify

event = ("OBS remove /cache ((so)) bound=:1.4 sender=:1.4 owner=:1.4 item=/field "
         "target=1 page=1 doc=0 dialog=0 chain=1 verified=0 validating=0 change=1 sent=1")
assert classify(event) == "page"
assert classify(event.replace("((so))", "(so)")) == "malformed"
assert classify(event.replace("owner=:1.4", "owner=:1.5")) == "owner mismatch"
assert classify(event.replace("page=1", "page=0")) == "unrelated"
assert classify(event.replace("page=1", "page=0").replace("change=1", "change=0")) == "chain"
assert classify(event.replace("page=1 doc=0", "page=0 doc=1")) == "doc"
