"""Programming adaptations of the held-out CS questions, with private cases."""
from itertools import product, combinations
import random

tasks={}
def add(level,i,title,spec,cases):
    key=f"{level}_computer_science:{i}"
    tasks[key]=(title,spec,list(cases))
def hs(i,title,spec,cases):add("high_school",i,title,spec,cases)
def cs(i,title,spec,cases):add("college",i,title,spec,cases)
hs(59,"列表最小值","solve(xs): return the smallest integer in a nonempty list.",[([x],min(x)) for x in [[1,2,3,4],[9],[-5,2,-9],[8,8],[-2,-2,0]]])
hs(70,"嵌套计数","solve(y): start a counter at zero; repeat three times an inner loop of y increments. Return the final counter for positive integer y.",[([n],3*n) for n in [1,2,7,21,103]])
hs(74,"姓名查找","solve(names,target): return the 1-based index of target among distinct strings, or 0 if absent.",[([a,b],a.index(b)+1 if b in a else 0) for a,b in [([],"x"),(["a","b","c"],"b"),(["b","a"],"b"),(["a","b"],"b"),(["a"],"z")]])
hs(5,"十六进制上限","solve(d): return the largest nonnegative integer representable by d hexadecimal digits, for 1 <= d <= 16.",[([n],16**n-1) for n in [1,2,3,8,16]])
hs(47,"布尔表达式","solve(xs,i,m): return the Boolean value of (xs[i] == m) OR NOT (m != xs[i]); i is a valid nonnegative index.",[([[2,4,2],i,m], [2,4,2][i]==m) for i,m in product(range(3),[2,4,7])])
hs(30,"定宽加法","solve(a,b,bits): add two unsigned integers, keeping only the lowest bits bits. Both inputs fit in that width.",[([a,b,w],(a+b)%(2**w)) for a,b,w in [(5,3,3),(2,3,4),(0,0,1),(255,255,8),(1,1,1)]])
hs(97,"负索引","solve(xs,k): return the Python list element at index k. k is a valid negative integer; the list may contain strings or integers.",[([a,k],a[k]) for a,k in [(["a","Chemistry",0,1],-3),([1],-1),([3,7],-2),(["x","z"],-1)]])
hs(27,"循环入口条件","solve(a,b,c): return True exactly when the loop with guard (a > b or a > c) never enters its body at the initial check.",[([a,b,c],not(a>b or a>c)) for a,b,c in product([-1,0,1],repeat=3)])
hs(28,"书名去重排序","solve(a,b): return a new sorted list of the distinct case-sensitive book titles occurring in either list; use Python string ordering.",[([a,b],sorted(set(a+b))) for a,b in [([],[]),(["z","a","a"],["a","B"]),(["t"],[]),([],["b","A","b"]),(["foo"],["Foo"])]])
cs(21,"最短环","solve(n,edges): return the length in edges of the shortest simple cycle of an undirected simple graph on vertices 0 through n-1, or -1 if none. edges contains unordered vertex pairs. n <= 30.",[([n,e],v) for n,e,v in [(4,[], -1),(4,[[0,1],[1,2],[2,3]],-1),(3,[[0,1],[1,2],[2,0]],3),(5,[[1,2],[2,3],[3,4],[4,1]],4),(7,[[0,1],[1,2],[2,3],[3,0],[4,5],[5,6],[6,4]],3),(5,[[0,1],[1,2],[2,3],[3,4],[4,0]],5)]])
cs(86,"最小生成树","solve(n,edges): return the total weight of a minimum spanning tree of a connected undirected graph on vertices 0 through n-1. Each edge is [u,v,positive_weight].", [([n,e],v) for n,e,v in [(1,[],0),(3,[[0,1,8],[0,2,3],[1,2,4]],7),(4,[[0,1,1],[1,2,1],[0,2,1],[2,3,9]],11),(3,[[1,2,11],[0,1,1]],12),(4,[[0,3,8],[1,3,6],[0,1,2],[1,2,4],[2,3,3]],9)]])
cs(60,"最近公共祖先","solve(parent,u,v): return the lowest common ancestor in a rooted tree. parent[root] is -1 and every other entry is the parent index. Nodes use zero-based indices.",[([p,u,v],a) for p,u,v,a in [([-1],0,0,0),([-1,0,0,1,1],3,4,1),([-1,0,0,1,1],2,4,0),([2,0,-1,2],1,0,0),([2,0,-1,2],1,3,2),([-1,0,1,2],2,3,2)]])
cs(84,"递推求值","solve(n): compute f(1)=0, f(2k)=f(2k+1)=f(k)+log2(k) for integer n>=1. Return a number; absolute tolerance 1e-7.",[])
import math
for n in [1,2,3,4,7,8,11,31,1001]:
    k=n;s=0
    while k>1:
        k//=2;s+=math.log2(k)
    tasks["college_computer_science:84"][2].append(([n],s))
