from ortools.constraint_solver import routing_enums_pb2
from ortools.constraint_solver import pywrapcp
import matplotlib.pyplot as plt
import math

# ==============================
# 1. TẠO DỮ LIỆU
# ==============================
def tao_du_lieu():
    data = {}

    data['locations'] = [
        (50, 50),  # depot
        (20, 60),
        (80, 60),
        (20, 20),
        (80, 20),
        (50, 80),
        (10, 40)
    ]

    # Ma trận khoảng cách
    distance_matrix = []
    for from_node in data['locations']:
        row = []
        for to_node in data['locations']:
            dist = int(math.hypot(
                from_node[0] - to_node[0],
                from_node[1] - to_node[1]
            ))
            row.append(dist)
        distance_matrix.append(row)

    data['distance_matrix'] = distance_matrix

    data['demands'] = [0, 4, 6, 3, 5, 4, 2]

    data['time_windows'] = [
        (0, 100),
        (10, 50),
        (10, 60),
        (20, 70),
        (0, 40),
        (10, 80),
        (10, 50)
    ]

    data['vehicle_capacities'] = [10, 10]
    data['num_vehicles'] = 2
    data['depot'] = 0

    return data


# ==============================
# 2. VẼ LỘ TRÌNH
# ==============================
def ve_lo_trinh(data, manager, routing, solution):
    colors = ['red', 'blue']
    plt.figure(figsize=(7, 7))

    # vẽ điểm
    for i, (x, y) in enumerate(data['locations']):
        if i == 0:
            plt.scatter(x, y, color="black", s=200)
            plt.text(x + 1, y + 1, "Depot")
        else:
            plt.scatter(x, y, color="black")
            plt.text(x + 1, y + 1, str(i))

    # vẽ route
    for vehicle_id in range(data['num_vehicles']):
        index = routing.Start(vehicle_id)
        route_x, route_y = [], []

        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            x, y = data['locations'][node]
            route_x.append(x)
            route_y.append(y)
            index = solution.Value(routing.NextVar(index))

        node = manager.IndexToNode(index)
        x, y = data['locations'][node]
        route_x.append(x)
        route_y.append(y)

        plt.plot(route_x, route_y, color=colors[vehicle_id],
                 linewidth=2, label=f"Xe {vehicle_id}")

    plt.title("TABU SEARCH - VRPTWSD")
    plt.legend()
    plt.grid()
    plt.show()


# ==============================
# 3. IN KẾT QUẢ CHI TIẾT
# ==============================
def print_solution(data, manager, routing, solution):
    total_distance = 0

    for vehicle_id in range(data['num_vehicles']):
        index = routing.Start(vehicle_id)
        plan_output = f"Xe {vehicle_id}: "

        route_distance = 0

        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            plan_output += f"{node} -> "
            previous_index = index
            index = solution.Value(routing.NextVar(index))

            route_distance += routing.GetArcCostForVehicle(
                previous_index, index, vehicle_id
            )

        plan_output += "0"

        print(plan_output)
        print(f"Khoảng cách xe {vehicle_id}: {route_distance}")

        total_distance += route_distance

    print(f"\n>>> TỔNG CHI PHÍ: {total_distance}")


# ==============================
# 4. MAIN (TABU SEARCH)
# ==============================
def main():
    data = tao_du_lieu()

    manager = pywrapcp.RoutingIndexManager(
        len(data['distance_matrix']),
        data['num_vehicles'],
        data['depot']
    )

    routing = pywrapcp.RoutingModel(manager)

    # khoảng cách
    def distance_callback(from_index, to_index):
        return data['distance_matrix'][
            manager.IndexToNode(from_index)
        ][
            manager.IndexToNode(to_index)
        ]

    transit_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

    # tải trọng
    def demand_callback(from_index):
        return data['demands'][manager.IndexToNode(from_index)]

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)

    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index,
        0,
        data['vehicle_capacities'],
        True,
        "Capacity"
    )

    # time window
    routing.AddDimension(
        transit_callback_index,
        30,
        100,
        False,
        "Time"
    )

    time_dimension = routing.GetDimensionOrDie("Time")

    for i, time_window in enumerate(data['time_windows']):
        if i == 0:
            continue
        index = manager.NodeToIndex(i)
        time_dimension.CumulVar(index).SetRange(
            time_window[0],
            time_window[1]
        )

    # split delivery (cho phép bỏ qua với penalty)
    for node in range(1, len(data['demands'])):
        routing.AddDisjunction(
            [manager.NodeToIndex(node)],
            1000
        )

    # ==============================
    # 🔥 TABU SEARCH CONFIG
    # ==============================
    search_parameters = pywrapcp.DefaultRoutingSearchParameters()

    # lời giải ban đầu
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )

    # 👉 TABU SEARCH
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.TABU_SEARCH
    )

    # thời gian chạy
    search_parameters.time_limit.seconds = 10

    # log (để bạn show iteration)
    search_parameters.log_search = True

    # ==============================
    # SOLVE
    # ==============================
    solution = routing.SolveWithParameters(search_parameters)

    if solution:
        print("\n===== KẾT QUẢ TABU SEARCH =====\n")
        print_solution(data, manager, routing, solution)
        ve_lo_trinh(data, manager, routing, solution)
    else:
        print("Không tìm được lời giải")


if __name__ == "__main__":
    main()