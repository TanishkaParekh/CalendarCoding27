class Solution:
    def isAnagram(self, s: str, t: str) -> bool:
        if len(s) != len(t):
            return False
        sn = sorted(s)
        tn = sorted(t)
        
        return sn == tn

        
