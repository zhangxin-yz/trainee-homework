import json,os

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contacts.json")

with open(path, "r") as file:
    my_dict = json.load(file)
    counter = {}
    for i in range(len(my_dict)):
        dept = my_dict[i]["department"]
        if dept in counter:
            counter[dept] += 1
        else:
            counter[dept] = 1
    print(f"共有{len(counter)}个部门、{len(my_dict)}个员工,各部门人数统计如下:")
    for j in range(len(counter)):
        print(f"{list(counter.keys())[j]}共有: {list(counter.values())[j]}人")
