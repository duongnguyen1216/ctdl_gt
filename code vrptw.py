import random
import math
import copy

# =========================
# TẠO DỮ LIỆU
# =========================
def create_data(n=15):
    data = {}
    data['depot'] = 0

    data['coords'] = [(50, 50)]
    for _ in range(n):
        data['coords'].append((random.randint(0, 100), random.randint(0, 100)))

    data['demand'] = [0] + [random.randint(1, 10) for _ in range(n)]
    data['time_window'] = [(0, 1000)] + [(0, 200) for _ in range(n)]

    data['vehicle_capacity'] = 30
    return data

def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])

# =========================
# TÍNH COST
# =========================
def route_cost(route, data):
    cost = 0
    coords = data['coords']
    for i in range(len(route) - 1):
        cost += distance(coords[route[i]], coords[route[i+1]])
    return cost

def total_cost(solution, data):
    return sum(route_cost(r, data) for r in solution)

# =========================
# KHỞI TẠO NGHIỆM (Algorithm 1 - VRPTW)
# =========================
def initial_solution(data):
    customers = list(range(1, len(data['coords'])))
    random.shuffle(customers)

    solution = []
    capacity = data['vehicle_capacity']

    while customers:
        route = [0]
        load = 0

        i = 0
        while i < len(customers):
            c = customers[i]
            if load + data['demand'][c] <= capacity:
                route.append(c)
                load += data['demand'][c]
                customers.pop(i)
            else:
                i += 1

        route.append(0)
        solution.append(route)

    return solution

# =========================
# NEIGHBORHOOD
# =========================
def relocate(solution):
    new_solution = copy.deepcopy(solution)
    r1 = random.choice(new_solution)
    r2 = random.choice(new_solution)

    if len(r1) <= 3:
        return new_solution

    i = random.randint(1, len(r1)-2)
    node = r1.pop(i)

    j = random.randint(1, len(r2)-1)
    r2.insert(j, node)

    return new_solution

def exchange(solution):
    new_solution = copy.deepcopy(solution)
    r1, r2 = random.sample(new_solution, 2)

    if len(r1) <= 2 or len(r2) <= 2:
        return new_solution

    i = random.randint(1, len(r1)-2)
    j = random.randint(1, len(r2)-2)

    r1[i], r2[j] = r2[j], r1[i]
    return new_solution

def two_opt(solution):
    new_solution = copy.deepcopy(solution)
    r = random.choice(new_solution)

    if len(r) <= 4:
        return new_solution

    i, j = sorted(random.sample(range(1, len(r)-1), 2))
    r[i:j] = reversed(r[i:j])

    return new_solution

# =========================
# TABU SEARCH
# =========================
def tabu_search(data, iterations=200):
    current = initial_solution(data)
    best = current
    tabu_list = []

    for _ in range(iterations):
        neighbors = []

        for _ in range(20):
            neighbors.append(relocate(current))
            neighbors.append(exchange(current))
            neighbors.append(two_opt(current))

        neighbors = sorted(neighbors, key=lambda s: total_cost(s, data))

        for sol in neighbors:
            if sol not in tabu_list:
                current = sol
                break

        if total_cost(current, data) < total_cost(best, data):
            best = current

        tabu_list.append(current)
        if len(tabu_list) > 10:
            tabu_list.pop(0)

    return best

# =========================
# RUN
# =========================
if __name__ == "__main__":
    data = create_data()
    best = tabu_search(data)

    print("VRPTW Solution:")
    for r in best:
        print(r)
    print("Cost:", total_cost(best, data))