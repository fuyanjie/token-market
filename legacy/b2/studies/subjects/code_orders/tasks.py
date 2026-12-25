"""Independent orders adapted from Google's sanitized MBPP. Examples are judge-only."""
import math
from itertools import product
tasks={};family={}
def add(i,label,kind,spec,inputs,reference):
    key=str(i);family[key]=kind
    tasks[key]=(label,spec,[(args,reference(*args)) for args in inputs])
add(6,"单比特差异","representation","solve(a,b): for nonnegative integers return a bool: do they differ in exactly one binary bit?",[[a,b] for a,b in product([0,1,2,7,256],[0,1,3,7,257])],lambda a,b:bin(a^b).count("1")==1)
add(12,"按行和排序","collection","solve(matrix): return its rows sorted by increasing sum; preserve original order on ties. Rows are lists of integers.",[[x] for x in [[],[[1],[],[-3]],[[2],[1,1],[0,2]],[[9,-9],[-2],[3]]]],lambda x:sorted(x,key=sum))
add(61,"等和数字子串","algorithm","solve(s): count nonempty contiguous substrings whose digit sum equals their length. The string contains only ASCII digits and may be empty.",[[x] for x in ["","0","1","111","021","20101","901012","0123456789"]],lambda s:sum(sum(map(int,s[i:j]))==j-i for i in range(len(s)) for j in range(i+1,len(s)+1)))
add(58,"异号判断","representation","solve(a,b): return True if one integer is strictly negative and the other strictly positive; zero has neither sign.",[[a,b] for a,b in product([-9,-1,0,2],[0,1,-2])],lambda a,b:a*b<0)
add(8,"列表逐项平方","count","solve(xs): return a list of the squares of the integers in xs in their input order.",[[x] for x in [[],[0],[-1,4,-1],[13,-2,0]]],lambda x:[v*v for v in x])
add(9,"最小回转周期","algorithm","solve(s): for a nonempty string return the smallest positive number of one-character cyclic left rotations that restore s.",[[s] for s in ["a","aaaa","ababa","abab","abcabc","abcac","xyzxyzxyz"]],lambda s:next(i for i in range(1,len(s)+1) if s[i:]+s[:i]==s))
add(99,"整数转二进制","representation","solve(n): return a string with the ordinary binary digits of nonnegative n, without a prefix or leading zeros; zero is represented by '0'.",[[n] for n in [0,1,2,5,255,1024,1025]],lambda n:format(n,"b"))
add(11,"移除首尾匹配","collection","solve(s,ch): remove just the first and last occurrences of one character ch from s. If it occurs once delete it once; if absent leave s unchanged.",[[s,c] for s,c in [("","a"),("abc","z"),("aba","b"),("aaaaa","a"),("bacad","a"),("abcba","b"),("abaca","a")]],lambda s,c:"".join(x for i,x in enumerate(s) if i not in [s.find(c),s.rfind(c)]))
add(68,"单调数组","representation","solve(xs): return a bool indicating that xs is nondecreasing or nonincreasing; equal neighboring integers are allowed. Length zero or one also qualifies.",[[x] for x in [[],[0],[3,3,1],[1,0,1],[2,2,2],[1,2,2,4],[4,1,2]]],lambda x:x==sorted(x) or x==sorted(x,reverse=True))
add(66,"正数计数","count","solve(xs): return the number of strictly positive integers in the supplied list.",[[x] for x in [[],[0],[-1,-2],[1,0,2,-1],[2,2,2]]],lambda x:sum(v>0 for v in x))
add(100,"下一个回文整数","algorithm","solve(n): return the smallest integer strictly greater than n whose ordinary decimal representation is a palindrome. 0 <= n <= 99999.",[[n] for n in [0,9,10,11,99,191,808,9999,12932]],lambda n:next(x for x in range(n+1,100002) if str(x)==str(x)[::-1]))
add(72,"平方差表示","representation","solve(n): for positive integer n return a bool indicating whether n equals x*x-y*y for some integers x>=y>=0.",[[n] for n in list(range(1,18))+[100,102,103]],lambda n:n%4!=2)
add(94,"最小次键的首值","collection","solve(pairs): each element is [name,score]. Return the name with lowest score, choosing the earliest input on ties. At least one pair.",[[p] for p in [[["a",5]],[["z",-2],["a",-2]],[["x",9],["b",1],["a",2]],[["a",7],["b",-1]]]],lambda p:min(p,key=lambda x:x[1])[0])
add(96,"因数计数","count","solve(n): return the number of positive divisors of positive integer n.",[[n] for n in [1,2,4,9,12,36,97,120]],lambda n:sum(n%k==0 for k in range(1,n+1)))
add(113,"整数字符串","representation","solve(s): return True exactly for a nonempty string of ASCII digits optionally preceded by a single + or - sign; reject whitespace and other characters.",[[s] for s in ["","0","+0","-12","+","1.2"," 2","--2","007","٣"]],lambda s:bool((t:=s[1:] if s[:1] in ["+","-"] else s) and t.isascii() and t.isdigit()))
add(4,"前 n 大","collection","solve(xs,n): return the n largest integers as a descending list, retaining duplicates; 0 <= n <= len(xs).",[[x,n] for x,n in [([],0),([4,4,3],2),([-1,9,3],0),([-3,-4,-1],2),([4,3,2],3)]],lambda x,n:sorted(x,reverse=True)[:n])
