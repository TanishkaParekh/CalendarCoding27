class Solution:
    def groupAnagrams(self, strs: list[str]) -> list[list[str]]:
        h={}
        for i in range(len(strs)):
            w = " ".join(sorted(strs[i]))
            if w not in h:
                h[w] = []
            h[w].append(strs[i])
        return list(h.values())
