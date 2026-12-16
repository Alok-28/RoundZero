"""Reference solutions for the coding problem bank.

They are used to generate and verify expected outputs, and live in tests so they are never served.
Tree arguments arrive as TreeNode and linked lists as ListNode (see app.coding.structures).
"""

import heapq
from collections import Counter, defaultdict, deque

from app.coding.structures import ListNode


def pair_to_target(nums, target):
    seen = {}
    for index, value in enumerate(nums):
        if target - value in seen:
            return [seen[target - value], index]
        seen[value] = index
    return []


def balanced_brackets(s):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for char in s:
        if char in pairs:
            if not stack or stack.pop() != pairs[char]:
                return False
        else:
            stack.append(char)
    return not stack


def merge_sorted_lists(first, second):
    dummy = tail = ListNode(0)
    while first and second:
        if first.val <= second.val:
            tail.next, first = first, first.next
        else:
            tail.next, second = second, second.next
        tail = tail.next
    tail.next = first or second
    return dummy.next


def best_trade_profit(prices):
    low, best = float("inf"), 0
    for price in prices:
        low = min(low, price)
        best = max(best, price - low)
    return best


def is_clean_palindrome(s):
    cleaned = [char.lower() for char in s if char.isalnum()]
    return cleaned == cleaned[::-1]


def tree_depth(root):
    if root is None:
        return 0
    return 1 + max(tree_depth(root.left), tree_depth(root.right))


def first_unique_index(s):
    counts = Counter(s)
    for index, char in enumerate(s):
        if counts[char] == 1:
            return index
    return -1


def find_in_sorted(nums, target):
    low, high = 0, len(nums) - 1
    while low <= high:
        mid = (low + high) // 2
        if nums[mid] == target:
            return mid
        if nums[mid] < target:
            low = mid + 1
        else:
            high = mid - 1
    return -1


def reverse_list(head):
    previous = None
    while head:
        head.next, previous, head = previous, head, head.next
    return previous


def missing_number(nums):
    n = len(nums)
    return n * (n + 1) // 2 - sum(nums)


def group_anagrams(words):
    groups = defaultdict(list)
    for word in words:
        groups["".join(sorted(word))].append(word)
    return list(groups.values())


def most_frequent(nums, k):
    return [value for value, _ in Counter(nums).most_common(k)]


def longest_unique_run(s):
    last, start, best = {}, 0, 0
    for index, char in enumerate(s):
        if char in last and last[char] >= start:
            start = last[char] + 1
        last[char] = index
        best = max(best, index - start + 1)
    return best


def product_of_others(nums):
    result = [1] * len(nums)
    prefix = 1
    for index, value in enumerate(nums):
        result[index] = prefix
        prefix *= value
    suffix = 1
    for index in range(len(nums) - 1, -1, -1):
        result[index] *= suffix
        suffix *= nums[index]
    return result


def zero_sum_triplets(nums):
    nums = sorted(nums)
    found = []
    for i in range(len(nums) - 2):
        if i and nums[i] == nums[i - 1]:
            continue
        low, high = i + 1, len(nums) - 1
        while low < high:
            total = nums[i] + nums[low] + nums[high]
            if total < 0:
                low += 1
            elif total > 0:
                high -= 1
            else:
                found.append([nums[i], nums[low], nums[high]])
                low += 1
                while low < high and nums[low] == nums[low - 1]:
                    low += 1
                high -= 1
    return found


def search_rotated(nums, target):
    low, high = 0, len(nums) - 1
    while low <= high:
        mid = (low + high) // 2
        if nums[mid] == target:
            return mid
        if nums[low] <= nums[mid]:
            if nums[low] <= target < nums[mid]:
                high = mid - 1
            else:
                low = mid + 1
        elif nums[mid] < target <= nums[high]:
            low = mid + 1
        else:
            high = mid - 1
    return -1


def count_islands(grid):
    grid = [row[:] for row in grid]
    rows, cols = len(grid), len(grid[0]) if grid else 0
    islands = 0
    for r in range(rows):
        for c in range(cols):
            if grid[r][c] != 1:
                continue
            islands += 1
            queue = deque([(r, c)])
            grid[r][c] = 0
            while queue:
                y, x = queue.popleft()
                for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                    if 0 <= ny < rows and 0 <= nx < cols and grid[ny][nx] == 1:
                        grid[ny][nx] = 0
                        queue.append((ny, nx))
    return islands


def level_order(root):
    if root is None:
        return []
    levels, queue = [], deque([root])
    while queue:
        level = []
        for _ in range(len(queue)):
            node = queue.popleft()
            level.append(node.val)
            if node.left:
                queue.append(node.left)
            if node.right:
                queue.append(node.right)
        levels.append(level)
    return levels


def is_search_tree(root):
    def valid(node, low, high):
        if node is None:
            return True
        if not low < node.val < high:
            return False
        return valid(node.left, low, node.val) and valid(node.right, node.val, high)
    return valid(root, float("-inf"), float("inf"))


def merge_intervals(intervals):
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def fewest_coins(coins, amount):
    best = [0] + [amount + 1] * amount
    for value in range(1, amount + 1):
        for coin in coins:
            if coin <= value:
                best[value] = min(best[value], best[value - coin] + 1)
    return best[amount] if best[amount] <= amount else -1


def can_finish_courses(count, prerequisites):
    indegree = [0] * count
    graph = defaultdict(list)
    for course, required in prerequisites:
        graph[required].append(course)
        indegree[course] += 1
    queue = deque(i for i in range(count) if indegree[i] == 0)
    done = 0
    while queue:
        node = queue.popleft()
        done += 1
        for nxt in graph[node]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    return done == count


def all_subsets(nums):
    result = [[]]
    for value in nums:
        result += [subset + [value] for subset in result]
    return result


def days_until_warmer(temperatures):
    answer = [0] * len(temperatures)
    stack = []
    for index, value in enumerate(temperatures):
        while stack and temperatures[stack[-1]] < value:
            previous = stack.pop()
            answer[previous] = index - previous
        stack.append(index)
    return answer


def kth_largest(nums, k):
    return heapq.nlargest(k, nums)[-1]


def max_non_adjacent(nums):
    take, skip = 0, 0
    for value in nums:
        take, skip = skip + value, max(take, skip)
    return max(take, skip)


def trapped_water(heights):
    left, right = 0, len(heights) - 1
    left_max = right_max = water = 0
    while left < right:
        if heights[left] < heights[right]:
            left_max = max(left_max, heights[left])
            water += left_max - heights[left]
            left += 1
        else:
            right_max = max(right_max, heights[right])
            water += right_max - heights[right]
            right -= 1
    return water


def smallest_covering_window(s, t):
    need = Counter(t)
    missing = len(t)
    start = best_start = 0
    best_len = float("inf")
    for end, char in enumerate(s, 1):
        if need[char] > 0:
            missing -= 1
        need[char] -= 1
        if missing == 0:
            while need[s[start]] < 0:
                need[s[start]] += 1
                start += 1
            if end - start < best_len:
                best_start, best_len = start, end - start
            need[s[start]] += 1
            missing += 1
            start += 1
    return "" if best_len == float("inf") else s[best_start:best_start + best_len]


def median_of_two(first, second):
    merged = sorted(first + second)
    n = len(merged)
    return float(merged[n // 2]) if n % 2 else (merged[n // 2 - 1] + merged[n // 2]) / 2


def edit_distance(source, target):
    previous = list(range(len(target) + 1))
    for i, a in enumerate(source, 1):
        current = [i]
        for j, b in enumerate(target, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (a != b)))
        previous = current
    return previous[-1]


def largest_rectangle(heights):
    stack, best = [], 0
    for index, height in enumerate(heights + [0]):
        start = index
        while stack and stack[-1][1] > height:
            start, top = stack.pop()
            best = max(best, top * (index - start))
        stack.append((start, height))
    return best


def word_ladder_steps(begin, end, words):
    words = set(words)
    if end not in words:
        return 0
    queue, seen = deque([(begin, 1)]), {begin}
    while queue:
        word, steps = queue.popleft()
        if word == end:
            return steps
        for i in range(len(word)):
            for char in "abcdefghijklmnopqrstuvwxyz":
                candidate = word[:i] + char + word[i + 1:]
                if candidate in words and candidate not in seen:
                    seen.add(candidate)
                    queue.append((candidate, steps + 1))
    return 0


def merge_k_lists(lists):
    heap = [(node.val, index, node) for index, node in enumerate(lists) if node]
    heapq.heapify(heap)
    dummy = tail = ListNode(0)
    while heap:
        _, index, node = heapq.heappop(heap)
        tail.next = tail = node
        if node.next:
            heapq.heappush(heap, (node.next.val, index, node.next))
    return dummy.next


def window_maximums(nums, k):
    window, result = deque(), []
    for index, value in enumerate(nums):
        while window and nums[window[-1]] <= value:
            window.pop()
        window.append(index)
        if window[0] <= index - k:
            window.popleft()
        if index >= k - 1:
            result.append(nums[window[0]])
    return result


def invert_tree(root):
    if root:
        root.left, root.right = invert_tree(root.right), invert_tree(root.left)
    return root


def climb_ways(n):
    a, b = 1, 1
    for _ in range(n):
        a, b = b, a + b
    return a


__all__ = [name for name in dir() if not name.startswith("_") and name not in {"heapq", "Counter", "defaultdict", "deque", "ListNode", "TreeNode"}]
