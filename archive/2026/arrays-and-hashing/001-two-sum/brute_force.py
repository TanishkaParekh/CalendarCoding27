class Solution:
    def twoSum(self, nums: List[int], target: int) -> List[int]:
        l=len(nums)
        r=[]
        for i in range(0,l):
            for j in range(i+1,l):
                if nums[i]+nums[j] == target:
                    r.append(i)
                    r.append(j)
                    return r



        
