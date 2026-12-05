from hard_first import AuditInbox
def test_delivery():
 a=AuditInbox(1,warnings_only=True)
 for _ in range(2):a.send(0,'x','s',False,True,True,3)
 a.deliver(0)
 assert a.discount('y','s')==0
 a.deliver(1)
 assert a.discount('y','s')==a.discount('x','s')==1/6
 assert a.evidence('y','s')==(0,0,0,0)
 a.send(1,'x','s',False,False,False,3)
 a.deliver(2)
 assert a.discount('y','s')==1/6 and a.discount('x','s')==1/7
if __name__=='__main__':test_delivery()
