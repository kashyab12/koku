        original = tree.data
        for read in range(2):
            require(worker.binding==binding and worker.id==previous.id)
            cap = remaining(deadline,5000)
            tree = worker.call(client.TREE,client.words(1048576),budget=cap)
            row.setdefault('reads',[]).append(dict(receipt=list(tree[:5]),budget=cap))
            row['tree_bytes'].append(len(tree.data))
            require(worker.binding==binding and worker.id==tree.id==previous.id+1)
            require(tree.cause==tree.verified==0 and tree.generation>=previous.generation)
            if tree.status==1:
                require(tree.data==original)
                break
            require(not read and tree.status==-3 and not tree.data and
                    tree.generation>previous.generation and os.getenv('MODE')=='extra')
            try:
                cert = os.read(worker.proof,41)
            except BlockingIOError:
                cert = b''
            require(len(cert)==40)
            request,owner,floor,start,end = struct.unpack('<5Q',cert)
            require((request,owner,floor,end)==(tree.id,binding,previous.generation,tree.generation)
                    and floor<=start<end)
            row['drift'] = [request,owner,floor,start,end]
            previous = tree
            if interrupt:
                interrupt(True)
