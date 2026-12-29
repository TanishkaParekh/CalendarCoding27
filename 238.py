class Solution:
    def productExceptSelf(self, nums: list[int]) -> list[int]:
        n = len(nums)
        '''
        if 0 in nums:
            l = nums.count(0)
            if l == 1:
                output = [0]*n
                mul = 1
                index = 0
                for i in range(n):
                    if nums[i] != 0:
                        mul = mul*nums[i]
                    else:
                        index = i
                output[index] = mul
                return output
            else: 
                return [0]*n
                '''
        output =[1]*n
        for i in range(1,n):
                output[i] = nums[i-1] * output[i-1]
        prev = 1
        for i in range(0,n-1):
            if i==0:
                output[n-1-i-1] = nums[n-i-1] * output[n-1-i-1]
                prev = nums[n-i-1]
            else:
                output[n-1-i-1] = (nums[n-i-1] * prev)*output[n-1-i-1]
                prev = prev*nums[n-i-1]

        return output
