"""The folders of League's item shop: Fighter, Marksman, Assassin, Mage, Tank and Support.

Riot's Data Dragon does not tell which folder an item is in, so they are listed here for every finished item. They come from
League's own item files, patch 26.24. An item that is newer than this list gets its folder from its stats.
"""

PATCH = "26.24"
FOLDERS = ("Fighter", "Marksman", "Assassin", "Mage", "Tank", "Support")  # In the order of the shop.
LISTED = {
    "Fighter": "2501 2517 3004 3026 3053 3071 3072 3073 3074 3078 3091 3139 3153 3156 3161 3181 3302 3742 3748 "
               "6333 6609 6610 6631 6662 6692",
    "Marksman": "2512 2523 3004 3026 3031 3032 3033 3036 3046 3072 3085 3087 3091 3094 3095 3115 3124 3139 3153 "
                "3156 3302 3508 6672 6673 6675 6676",
    "Assassin": "2520 3004 3026 3142 3146 3156 3179 3814 6609 6676 6694 6695 6696 6697 6698 6699 6701",
    "Mage": "2503 2510 2522 3003 3041 3089 3100 3102 3115 3116 3118 3135 3137 3146 3152 3157 3165 4005 4628 "
            "4629 4633 4645 4646 6653 6655 6657 8010",
    "Tank": "2501 2502 2504 2524 2525 3050 3065 3068 3075 3083 3084 3109 3110 3119 3143 3190 3742 3748 4401 "
            "6662 6664 6665 8020",
    "Support": "2065 2524 2526 3050 3075 3107 3109 3110 3165 3190 3222 3504 4005 6616 6617 6620 6621 8020",
}
IN_FOLDER = {name: {int(number) for number in numbers.split()} for name, numbers in LISTED.items()}


def folders_of(number, item):
    """The folders this item is in, like in the game. Some items are in more than one."""
    return [name for name in FOLDERS if number in IN_FOLDER[name]] or guess(item)


def guess(item):
    """The folder of an item that is not in the list, from its stats."""
    found = []
    if item["ap"]:
        found.append("Mage")
    if item["crit"] or item["speed"] and not item["ap"]:
        found.append("Marksman")
    elif item["ad"]:
        found.append("Fighter" if item["hp"] or item["armor"] or item["mr"] else "Assassin")
    if not found:
        found.append("Tank" if item["armor"] or item["mr"] or item["hp"] else "Support")
    return found


def own_folder(usual, items, tags):
    """The folder of a champion: the one with most of its usual items. tags are Riot's classes, they decide when it is even."""
    order = [t for t in tags if t in FOLDERS] + [f for f in FOLDERS if f not in tags]
    count = {name: sum(name in folders_of(i, items[str(i)]) for i in usual) for name in order}
    return max(order, key=lambda name: (count[name], -order.index(name)))
