class Solution:
    def isPrefixString(self, s: str, words: list[str]) -> bool:
        if len(s)<len(words[0]):
            return False
        l = len(words[0])
        concat = ""
        for i in range(len(words)):
            concat+=words[i]
            if s == concat:
                return True
        return False
