
import matplotlib.pyplot as plt
from io import BytesIO

def generate_plot(data, plot_type, x_axis=None, y_axis=None, column=None):
    plt.figure(figsize=(10, 6))

    if plot_type == "bar":
        plt.bar(data[x_axis], data[y_axis])
        plt.xlabel(x_axis)
        plt.ylabel(y_axis)
        plt.title(f"{y_axis} by {x_axis}")

    elif plot_type == "pie":
        counts = data[column].value_counts()
        plt.pie(counts, labels=counts.index, autopct='%1.1f%%', startangle=140)
        plt.title(f"Distribution of {column}")

    elif plot_type == "line":
        plt.plot(data[x_axis], data[y_axis], marker='o')
        plt.xlabel(x_axis)
        plt.ylabel(y_axis)
        plt.title(f"{y_axis} over {x_axis}")
        plt.grid(True)

    elif plot_type == "scatter":
        plt.scatter(data[x_axis], data[y_axis])
        plt.xlabel(x_axis)
        plt.ylabel(y_axis)
        plt.title(f"{y_axis} vs {x_axis}")

    else:
        print(f"Unsupported graph type: {plot_type}")
        return None
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    buf = BytesIO()
    plt.savefig(buf, format='png')
    plt.close()
    buf.seek(0)
    
    return buf