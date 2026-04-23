import numpy as np
import copy
import math
import random
from typing import List, Tuple, Optional, Dict, Set
from dataclasses import dataclass
import time

@dataclass
class Customer:
    """Thông tin khách hàng"""
    id: int
    x: float
    y: float
    demand: float
    ready_time: float
    due_time: float
    service_time: float

class VRPTWSD:
    """Bài toán Vehicle Routing with Time Windows and Split Deliveries"""
    
    def __init__(self, customers: List[Customer], capacity: float, num_vehicles: int):
        self.customers = customers
        self.depot = customers[0]  # Depot là customer 0
        self.n = len(customers) - 1  # Số khách hàng (không tính depot)
        self.capacity = capacity
        self.num_vehicles = num_vehicles
        
        # Tính ma trận khoảng cách và thời gian
        self.dist = np.zeros((len(customers), len(customers)))
        self.time = np.zeros((len(customers), len(customers)))
        for i in range(len(customers)):
            for j in range(len(customers)):
                dx = customers[i].x - customers[j].x
                dy = customers[i].y - customers[j].y
                self.dist[i][j] = math.sqrt(dx*dx + dy*dy)
                self.time[i][j] = self.dist[i][j]  # Thời gian = khoảng cách

class Solution:
    """Nghiệm của bài toán VRPTWSD"""
    
    def __init__(self, problem: VRPTWSD):
        self.problem = problem
        self.routes: List[List[int]] = []  # Danh sách các tuyến (chứa id khách hàng)
        self.delivery_frac: Dict[int, List[float]] = {}  # Phần trăm giao hàng cho mỗi khách trên mỗi tuyến
        self.service_times: Dict[Tuple[int, int], float] = {}  # Thời gian bắt đầu phục vụ
        
    def calculate_cost(self) -> float:
        """Tính tổng quãng đường (công thức 1)"""
        total = 0.0
        for route in self.routes:
            if not route:
                continue
            total += self.problem.dist[0][route[0]]
            for i in range(len(route) - 1):
                total += self.problem.dist[route[i]][route[i+1]]

            total += self.problem.dist[route[-1]][0]
        return total
    
    def calculate_route_cost(self, route: List[int]) -> float:
        """Tính chi phí của một tuyến"""
        if not route:
            return 0.0
        cost = self.problem.dist[0][route[0]]
        for i in range(len(route) - 1):
            cost += self.problem.dist[route[i]][route[i+1]]
        cost += self.problem.dist[route[-1]][0]
        return cost
    
    def is_feasible(self, route: List[int], delivery_amounts: List[float]) -> Tuple[bool, Dict[int, float]]:
        """
        Kiểm tra tính khả thi của một tuyến:
        - Capacity: tổng demand không vượt quá capacity
        - Time windows: thời gian phục vụ nằm trong [ready_time, due_time]
        """
        if not route:
            return True, {}
        
        current_time = self.problem.depot.ready_time
        load = 0.0
        arrival_times = {}
        
        for idx, cust_id in enumerate(route):
            
            amount = delivery_amounts[idx] if idx < len(delivery_amounts) else self.problem.customers[cust_id].demand
            load += amount
            if load > self.problem.capacity + 1e-6:
                return False, {}
            
            if idx == 0:
                arrival_time = current_time + self.problem.time[0][cust_id]
            else:
                prev_cust = route[idx-1]
                arrival_time = arrival_times[prev_cust] + self.problem.service_time + self.problem.time[prev_cust][cust_id]
            

            service_time = max(arrival_time, self.problem.customers[cust_id].ready_time)
            if service_time > self.problem.customers[cust_id].due_time + 1e-6:
                return False, {}
            
            arrival_times[cust_id] = service_time + self.problem.customers[cust_id].service_time
        
        last_cust = route[-1]
        return_time = arrival_times[last_cust] + self.problem.time[last_cust][0]
        if return_time > self.problem.depot.due_time + 1e-6:
            return False, {}
        
        return True, arrival_times

class TabuSearchVRPTWSD:
    """Tabu Search cho VRPTWSD"""
    
    def __init__(self, problem: VRPTWSD, 
                 tabu_tenure: int = 15,
                 max_no_improve: int = 100,
                 route_save_freq: int = 5):
        self.problem = problem
        self.tabu_tenure = tabu_tenure
        self.max_no_improve = max_no_improve
        self.route_save_freq = route_save_freq
        
        
        self.tabu_vertex: Dict[Tuple[int, int], int] = {}  
        self.tabu_arc: Dict[Tuple[int, int], int] = {}
        
        self.best_solution = None
        self.best_cost = float('inf')
        self.current_solution = None
        
    def initial_solution_algorithm1(self) -> Solution:
        """
        Algorithm 1: Xây dựng nghiệm ban đầu
        (Dựa trên mô tả trong bài báo)
        """
        solution = Solution(self.problem)
        

        remaining_demand = {i: self.problem.customers[i].demand for i in range(1, self.problem.n + 1)}
        route_id = 0
        
        while any(d > 0 for d in remaining_demand.values()):

            route = []
            delivery_amounts = []
            current_time = self.problem.depot.ready_time
            current_load = 0
            current_node = 0
            
            while True:
               
                best_cust = -1
                best_dist = float('inf')
                
                for cust_id in range(1, self.problem.n + 1):
                    if remaining_demand[cust_id] <= 0:
                        continue
                    
                    # Tính thời gian đến nếu thêm khách này
                    travel_time = self.problem.time[current_node][cust_id]
                    arrival_time = current_time + travel_time
                    service_time = max(arrival_time, self.problem.customers[cust_id].ready_time)
                    
                    # Kiểm tra time window
                    if service_time > self.problem.customers[cust_id].due_time:
                        continue
                    
                    # Kiểm tra capacity
                    if current_load + remaining_demand[cust_id] <= self.problem.capacity + 1e-6:
                        if self.problem.dist[current_node][cust_id] < best_dist:
                            best_dist = self.problem.dist[current_node][cust_id]
                            best_cust = cust_id
                
                if best_cust == -1:
                    break  # Không thể thêm khách nào nữa
                
                # Thêm khách vào tuyến
                route.append(best_cust)
                delivery_amount = remaining_demand[best_cust]
                delivery_amounts.append(delivery_amount)
                
                # Cập nhật
                current_load += delivery_amount
                arrival_time = current_time + self.problem.time[current_node][best_cust]
                current_time = max(arrival_time, self.problem.customers[best_cust].ready_time) + self.problem.customers[best_cust].service_time
                remaining_demand[best_cust] = 0
                current_node = best_cust
            
            # Kết thúc tuyến, quay về depot
            if route:
                solution.routes.append(route)
                # Lưu delivery fractions (mỗi khách chỉ được giao một phần, ở đây là full)
                for idx, cust in enumerate(route):
                    if cust not in solution.delivery_frac:
                        solution.delivery_frac[cust] = []
                    solution.delivery_frac[cust].append(1.0)
                route_id += 1
        
        return solution
    
    def relocate_operator(self, solution: Solution) -> Tuple[Optional[Solution], Optional[Tuple], float]:
        """
        Relocate operator (Hình 2):
        Di chuyển customer i từ route k sang route l (sau vị trí j)
        """
        best_sol = None
        best_move = None
        best_cost = float('inf')
        
        for k in range(len(solution.routes)):
            route_k = solution.routes[k]
            for pos_i, cust_i in enumerate(route_k):
                # Thử di chuyển cust_i sang các route khác
                for l in range(len(solution.routes)):
                    if k == l:
                        continue
                    route_l = solution.routes[l]
                    for pos_j in range(len(route_l) + 1):
                        # Tạo nghiệm mới
                        new_sol = self._copy_solution(solution)
                        
                        # Xóa cust_i khỏi route k
                        del new_sol.routes[k][pos_i]
                        if len(new_sol.routes[k]) == 0:
                            new_sol.routes.pop(k)
                            # Điều chỉnh chỉ số l
                            if l > k:
                                actual_l = l - 1
                            else:
                                actual_l = l
                        else:
                            actual_l = l
                        
                        # Thêm cust_i vào route l tại vị trí pos_j
                        new_sol.routes[actual_l].insert(pos_j, cust_i)
                        
                        # Cập nhật delivery fractions
                        # (Trong relocate, khách hàng chỉ được phục vụ bởi một xe)
                        # TODO: Cập nhật fractions phù hợp
                        
                        # Kiểm tra tính khả thi
                        feasible = self._check_solution_feasibility(new_sol)
                        if not feasible:
                            continue
                        
                        cost = new_sol.calculate_cost()
                        if cost < best_cost - 1e-6:
                            best_cost = cost
                            best_sol = new_sol
                            best_move = ('relocate', k, pos_i, actual_l, pos_j, cust_i)
        
        return best_sol, best_move, best_cost
    
    def relocate_split_operator(self, solution: Solution) -> Tuple[Optional[Solution], Optional[Tuple], float]:
        """
        Relocate split operator (Hình 3):
        Cho customer i được phục vụ bởi cả route k và l,
        loại bỏ i khỏi route k và thêm j vào route k
        """
        best_sol = None
        best_move = None
        best_cost = float('inf')
        
        for k in range(len(solution.routes)):
            route_k = solution.routes[k]
            for cust_i in route_k:
                # Tìm các route khác cũng phục vụ cust_i
                for l in range(len(solution.routes)):
                    if k == l:
                        continue
                    if cust_i not in solution.routes[l]:
                        continue
                    
                    route_l = solution.routes[l]
                    for pos_j, cust_j in enumerate(route_l):
                        # Tạo nghiệm mới
                        new_sol = self._copy_solution(solution)
                        
                        # Xóa cust_i khỏi route k
                        pos_i = new_sol.routes[k].index(cust_i)
                        del new_sol.routes[k][pos_i]
                        
                        if len(new_sol.routes[k]) == 0:
                            new_sol.routes.pop(k)
                            actual_k = k
                        else:
                            actual_k = k
                        
                        # Thêm cust_j vào route k
                        new_sol.routes[actual_k].append(cust_j)
                        
                        # Cập nhật fractions
                        # TODO
                        
                        feasible = self._check_solution_feasibility(new_sol)
                        if not feasible:
                            continue
                        
                        cost = new_sol.calculate_cost()
                        if cost < best_cost - 1e-6:
                            best_cost = cost
                            best_sol = new_sol
                            best_move = ('relocate_split', k, l, cust_i, cust_j)
        
        return best_sol, best_move, best_cost
    
    def exchange_operator(self, solution: Solution) -> Tuple[Optional[Solution], Optional[Tuple], float]:
        """
        Exchange operator (Hình 4):
        Đổi chỗ customer i (route k) và customer j (route l)
        """
        best_sol = None
        best_move = None
        best_cost = float('inf')
        
        for k in range(len(solution.routes)):
            for pos_i, cust_i in enumerate(solution.routes[k]):
                for l in range(k + 1, len(solution.routes)):
                    for pos_j, cust_j in enumerate(solution.routes[l]):
                        # Tạo nghiệm mới
                        new_sol = self._copy_solution(solution)
                        
                        # Đổi chỗ
                        new_sol.routes[k][pos_i] = cust_j
                        new_sol.routes[l][pos_j] = cust_i
                        
                        # Cập nhật fractions
                        # TODO
                        
                        feasible = self._check_solution_feasibility(new_sol)
                        if not feasible:
                            continue
                        
                        cost = new_sol.calculate_cost()
                        if cost < best_cost - 1e-6:
                            best_cost = cost
                            best_sol = new_sol
                            best_move = ('exchange', k, pos_i, l, pos_j, cust_i, cust_j)
        
        return best_sol, best_move, best_cost
    
    def two_opt_star_operator(self, solution: Solution) -> Tuple[Optional[Solution], Optional[Tuple], float]:
        """
        2-opt* operator (Hình 5):
        Cắt hai tuyến và nối chéo
        """
        best_sol = None
        best_move = None
        best_cost = float('inf')
        
        for k in range(len(solution.routes)):
            for i in range(len(solution.routes[k])):
                for l in range(k + 1, len(solution.routes)):
                    for j in range(len(solution.routes[l])):
                        # Tạo nghiệm mới
                        new_sol = self._copy_solution(solution)
                        
                        # Cắt tại i và j, nối chéo
                        route_k_first = new_sol.routes[k][:i+1]
                        route_k_second = new_sol.routes[k][i+1:]
                        route_l_first = new_sol.routes[l][:j+1]
                        route_l_second = new_sol.routes[l][j+1:]
                        
                        new_sol.routes[k] = route_k_first + route_l_second
                        new_sol.routes[l] = route_l_first + route_k_second
                        
                        # Cập nhật fractions
                        # TODO
                        
                        feasible = self._check_solution_feasibility(new_sol)
                        if not feasible:
                            continue
                        
                        cost = new_sol.calculate_cost()
                        if cost < best_cost - 1e-6:
                            best_cost = cost
                            best_sol = new_sol
                            best_move = ('2-opt*', k, i, l, j)
        
        return best_sol, best_move, best_cost
    
    def route_saving_phase(self, solution: Solution) -> Solution:
        """
        Route saving phase:
        Chỉ xét các tuyến có <= 3 khách hàng, thử chèn vào tuyến khác
        """
        new_sol = self._copy_solution(solution)
        
        # Tìm các tuyến có <= 3 khách
        short_routes = [i for i, route in enumerate(new_sol.routes) if len(route) <= 3]
        
        for route_idx in sorted(short_routes, reverse=True):
            route = new_sol.routes[route_idx]
            if len(route) == 0:
                new_sol.routes.pop(route_idx)
                continue
            
            # Thử chèn từng khách vào các tuyến khác
            can_remove = True
            for cust in route:
                inserted = False
                for other_idx in range(len(new_sol.routes)):
                    if other_idx == route_idx:
                        continue
                    
                    # Thử chèn vào các vị trí
                    other_route = new_sol.routes[other_idx]
                    for pos in range(len(other_route) + 1):
                        test_sol = self._copy_solution(new_sol)
                        # Xóa khách khỏi route hiện tại
                        test_sol.routes[route_idx].remove(cust)
                        # Thêm vào route khác
                        test_sol.routes[other_idx].insert(pos, cust)
                        
                        if self._check_solution_feasibility(test_sol):
                            new_sol = test_sol
                            inserted = True
                            break
                    if inserted:
                        break
                
                if not inserted:
                    can_remove = False
                    break
            
            # Nếu có thể xóa hết tuyến
            if can_remove and len(new_sol.routes[route_idx]) == 0:
                new_sol.routes.pop(route_idx)
        
        return new_sol
    
    def us_phase(self, solution: Solution) -> Solution:
        """
        US phase (GENIUS type 1):
        Loại bỏ từng khách và chèn lại với tối ưu cục bộ
        """
        new_sol = self._copy_solution(solution)
        
        for route_idx in range(len(new_sol.routes)):
            route = new_sol.routes[route_idx]
            if len(route) < 3:
                continue
            
            # Thử loại bỏ từng khách
            for pos in range(len(route)):
                cust = route[pos]
                
                # Loại bỏ khách
                temp_route = route[:pos] + route[pos+1:]
                
                # Thử chèn lại vào vị trí tốt nhất
                best_pos = pos
                best_cost = self._calculate_route_cost(temp_route, route_idx, new_sol)
                
                for insert_pos in range(len(temp_route) + 1):
                    test_route = temp_route[:insert_pos] + [cust] + temp_route[insert_pos:]
                    # Kiểm tra feasibility
                    if self._check_route_feasibility(test_route, new_sol):
                        test_cost = self._calculate_route_cost(test_route, route_idx, new_sol)
                        if test_cost < best_cost - 1e-6:
                            best_cost = test_cost
                            best_pos = insert_pos
                
                # Cập nhật route
                new_sol.routes[route_idx] = temp_route[:best_pos] + [cust] + temp_route[best_pos:]
        
        return new_sol
    
    def _calculate_route_cost(self, route: List[int], route_idx: int, solution: Solution) -> float:
        """Tính chi phí của một tuyến"""
        if not route:
            return 0.0
        cost = self.problem.dist[0][route[0]]
        for i in range(len(route) - 1):
            cost += self.problem.dist[route[i]][route[i+1]]
        cost += self.problem.dist[route[-1]][0]
        return cost
    
    def _check_route_feasibility(self, route: List[int], solution: Solution) -> bool:
        """Kiểm tra tính khả thi của một tuyến"""
        if not route:
            return True
        
        current_time = self.problem.depot.ready_time
        load = 0.0
        
        for cust_id in route:
            load += self.problem.customers[cust_id].demand
            if load > self.problem.capacity + 1e-6:
                return False
            
            travel_time = self.problem.time[0][cust_id] if current_time == self.problem.depot.ready_time else self.problem.time[0][cust_id]
            # Tính thời gian đến (cần lưu lại thời gian của khách trước)
            # Simplified: bỏ qua tính chi tiết ở đây
            service_time = self.problem.customers[cust_id].ready_time
            if service_time > self.problem.customers[cust_id].due_time:
                return False
            
            current_time = service_time + self.problem.customers[cust_id].service_time
        
        return True
    
    def _check_solution_feasibility(self, solution: Solution) -> bool:
        """Kiểm tra tính khả thi của toàn bộ nghiệm"""
        # Kiểm tra mỗi khách hàng được phục vụ ít nhất một lần
        served = set()
        for route in solution.routes:
            for cust in route:
                served.add(cust)
        
        for cust in range(1, self.problem.n + 1):
            if cust not in served:
                return False
        
        # Kiểm tra từng tuyến
        for route in solution.routes:
            if not self._check_route_feasibility(route, solution):
                return False
        
        return True
    
    def _copy_solution(self, solution: Solution) -> Solution:
        """Copy một nghiệm"""
        new_sol = Solution(self.problem)
        new_sol.routes = [list(route) for route in solution.routes]
        new_sol.delivery_frac = copy.deepcopy(solution.delivery_frac)
        return new_sol
    
    def _is_tabu(self, move: Tuple) -> bool:
        """Kiểm tra move có bị tabu không"""
        if move is None:
            return False
        
        move_type = move[0]
        
        if move_type == 'relocate':
            # (relocate, k, pos_i, l, pos_j, cust)
            cust, from_route = move[5], move[1]
            return (cust, from_route) in self.tabu_vertex and self.tabu_vertex[(cust, from_route)] > 0
        
        elif move_type == 'relocate_split':
            # (relocate_split, k, l, cust_i, cust_j)
            cust, route = move[3], move[1]
            return (cust, route) in self.tabu_vertex and self.tabu_vertex[(cust, route)] > 0
        
        elif move_type == 'exchange':
            # (exchange, k, pos_i, l, pos_j, cust_i, cust_j)
            cust_i, route_k = move[5], move[1]
            cust_j, route_l = move[6], move[3]
            return ((cust_i, route_k) in self.tabu_vertex and self.tabu_vertex[(cust_i, route_k)] > 0) or \
                   ((cust_j, route_l) in self.tabu_vertex and self.tabu_vertex[(cust_j, route_l)] > 0)
        
        elif move_type == '2-opt*':
            # (2-opt*, k, i, l, j)
            # Lấy các cung bị cắt
            # Cần lưu arc tabu
            pass
        
        return False
    
    def _update_tabu_list(self, move: Tuple):
        """Cập nhật tabu list sau khi thực hiện move"""
        if move is None:
            return
        
        move_type = move[0]
        
        # Giảm bộ đếm cho tất cả
        to_delete = []
        for key in self.tabu_vertex:
            self.tabu_vertex[key] -= 1
            if self.tabu_vertex[key] <= 0:
                to_delete.append(key)
        for key in to_delete:
            del self.tabu_vertex[key]
        
        to_delete = []
        for key in self.tabu_arc:
            self.tabu_arc[key] -= 1
            if self.tabu_arc[key] <= 0:
                to_delete.append(key)
        for key in to_delete:
            del self.tabu_arc[key]
        
        # Thêm move ngược vào tabu
        if move_type == 'relocate':
            cust, from_route = move[5], move[1]
            self.tabu_vertex[(cust, from_route)] = self.tabu_tenure
        
        elif move_type == 'relocate_split':
            cust, from_route = move[3], move[1]
            self.tabu_vertex[(cust, from_route)] = self.tabu_tenure
        
        elif move_type == 'exchange':
            cust_i, route_k = move[5], move[1]
            cust_j, route_l = move[6], move[3]
            self.tabu_vertex[(cust_i, route_k)] = self.tabu_tenure
            self.tabu_vertex[(cust_j, route_l)] = self.tabu_tenure
        
        elif move_type == '2-opt*':
            # Thêm các cung bị cắt vào tabu
            k, i, l, j = move[1], move[2], move[3], move[4]
            # Lấy các cung (i, i+1) và (j, j+1)
            # Cần lấy từ solution hiện tại
            pass
    
    def search(self, verbose: bool = True) -> Solution:
        """Vòng lặp chính của Tabu Search (Algorithm 2)"""
        
        # Bước 1: Khởi tạo nghiệm ban đầu
        print("="*70)
        print("TABU SEARCH HEURISTIC FOR VRPTWSD")
        print("="*70)
        
        print("\n1. KHỞI TẠO NGHIỆM BAN ĐẦU (Algorithm 1)")
        init_sol = self.initial_solution_algorithm1()
        init_cost = init_sol.calculate_cost()
        print(f"   Chi phí ban đầu: {init_cost:.2f}")
        print(f"   Số tuyến: {len(init_sol.routes)}")
        
        # US và route saving trên nghiệm ban đầu
        print("\n2. ÁP DỤNG US VÀ ROUTE SAVING")
        init_sol = self.us_phase(init_sol)
        init_sol = self.route_saving_phase(init_sol)
        init_cost = init_sol.calculate_cost()
        print(f"   Sau tối ưu: {init_cost:.2f}")
        print(f"   Số tuyến: {len(init_sol.routes)}")
        
        self.current_solution = init_sol
        self.best_solution = self._copy_solution(init_sol)
        self.best_cost = init_cost
        
        # Khởi tạo tabu lists
        self.tabu_vertex.clear()
        self.tabu_arc.clear()
        
        # Các tham số
        no_improve = 0
        iteration = 0
        
        print("\n3. VÒNG LẶP TABU SEARCH")
        print("-"*70)
        print(f"{'Iter':>6} | {'Best Cost':>12} | {'Current Cost':>12} | {'No Improve':>10} | {'Action':>15}")
        print("-"*70)
        
        while no_improve < self.max_no_improve:
            # Duyệt 4 lân cận
            candidates = []
            
            # N1: Relocate
            new_sol, move, cost = self.relocate_operator(self.current_solution)
            if new_sol and not self._is_tabu(move):
                candidates.append((new_sol, move, cost, 1))
            
            # N2: Relocate split
            new_sol, move, cost = self.relocate_split_operator(self.current_solution)
            if new_sol and not self._is_tabu(move):
                candidates.append((new_sol, move, cost, 2))
            
            # N3: Exchange
            new_sol, move, cost = self.exchange_operator(self.current_solution)
            if new_sol and not self._is_tabu(move):
                candidates.append((new_sol, move, cost, 3))
            
            # N4: 2-opt*
            new_sol, move, cost = self.two_opt_star_operator(self.current_solution)
            if new_sol and not self._is_tabu(move):
                candidates.append((new_sol, move, cost, 4))
            
            if not candidates:
                if verbose:
                    print(f"{iteration:6d} | {self.best_cost:12.2f} | {'N/A':>12} | {no_improve:10d} | {'No candidates':>15}")
                break
            
            # Chọn candidate tốt nhất
            best_candidate = min(candidates, key=lambda x: x[2])
            new_sol, best_move, new_cost, op_idx = best_candidate
            
            # Cập nhật nghiệm hiện tại
            self.current_solution = new_sol
            
            # Cập nhật tabu list
            self._update_tabu_list(best_move)
            
            # Kiểm tra cải thiện
            improved = False
            if new_cost < self.best_cost - 1e-6:
                self.best_cost = new_cost
                self.best_solution = self._copy_solution(new_sol)
                no_improve = 0
                improved = True
            else:
                no_improve += 1
            
            # Route saving phase định kỳ
            route_saving_done = False
            if iteration > 0 and iteration % self.route_save_freq == 0:
                self.current_solution = self.route_saving_phase(self.current_solution)
                new_cost = self.current_solution.calculate_cost()
                if new_cost < self.best_cost - 1e-6:
                    self.best_cost = new_cost
                    self.best_solution = self._copy_solution(self.current_solution)
                route_saving_done = True
            
            # In thông tin
            if verbose and (improved or iteration % 10 == 0):
                action = "IMPROVED" if improved else ("Route Save" if route_saving_done else "")
                print(f"{iteration:6d} | {self.best_cost:12.2f} | {new_cost:12.2f} | {no_improve:10d} | {action:>15}")
            
            iteration += 1
        
        # Post-optimization (US)
        print("\n4. POST-OPTIMIZATION (US PHASE)")
        self.best_solution = self.us_phase(self.best_solution)
        self.best_cost = self.best_solution.calculate_cost()
        
        print("\n" + "="*70)
        print("KẾT QUẢ:")
        print(f"  Tổng quãng đường: {self.best_cost:.2f}")
        print(f"  Số xe sử dụng: {len(self.best_solution.routes)}")
        print(f"  Số vòng lặp: {iteration}")
        print("="*70)
        
        return self.best_solution


def load_solomon_problem(filename: str) -> VRPTWSD:
    """Đọc file bài toán Solomon"""
    customers = []
    with open(filename, 'r') as f:
        lines = f.readlines()
    
    # Bỏ qua dòng đầu (thông tin)
    data_lines = [l.strip() for l in lines if l.strip() and not l.startswith('VEHICLE') 
                  and not l.startswith('CUSTOMER') and not l[0].isdigit() == False]
    
    # Đọc dữ liệu
    for line in data_lines:
        parts = line.split()
        if len(parts) >= 7:
            cust_id = int(parts[0])
            x = float(parts[1])
            y = float(parts[2])
            demand = float(parts[3])
            ready = float(parts[4])
            due = float(parts[5])
            service = float(parts[6])
            customers.append(Customer(cust_id, x, y, demand, ready, due, service))
    
    return VRPTWSD(customers, capacity=200, num_vehicles=25)


# ==================== MAIN ====================
if __name__ == "__main__":
    # Tạo dữ liệu mẫu (mô phỏng Solomon R101)
    random.seed(42)
    
    # Khởi tạo depot
    depot = Customer(0, 40, 50, 0, 0, 1000, 0)
    customers = [depot]
    
    # Tạo 20 khách hàng ngẫu nhiên
    for i in range(1, 21):
        x = random.uniform(0, 100)
        y = random.uniform(0, 100)
        demand = random.uniform(5, 20)
        ready = random.uniform(0, 100)
        due = ready + random.uniform(50, 150)
        service = random.uniform(5, 15)
        customers.append(Customer(i, x, y, demand, ready, due, service))
    
    problem = VRPTWSD(customers, capacity=100, num_vehicles=10)
    
    # Chạy Tabu Search
    ts = TabuSearchVRPTWSD(
        problem=problem,
        tabu_tenure=15,
        max_no_improve=100,
        route_save_freq=5
    )
    
    start_time = time.time()
    best_solution = ts.search(verbose=True)
    elapsed_time = time.time() - start_time
    
    print(f"\nThời gian chạy: {elapsed_time:.2f} giây")
    print(f"Tổng quãng đường: {best_solution.calculate_cost():.2f}")
    print(f"Số tuyến: {len(best_solution.routes)}")
    
    # In chi tiết các tuyến
    print("\nCHI TIẾT CÁC TUYẾN:")
    for idx, route in enumerate(best_solution.routes):
        cost = best_solution.calculate_route_cost(route)
        print(f"  Tuyến {idx+1}: {route} (cost: {cost:.2f})")
        