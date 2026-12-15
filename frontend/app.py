import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent))

import streamlit as st
import pandas as pd
import plotly.express as px
from api import request

st.set_page_config(page_title="Inventory Manager", page_icon="📦", layout="wide")
st.title("📦 Inventory & Order Management")

pages = ["Dashboard", "Categories", "Products", "Customers", "Orders"]
page = st.sidebar.radio("Navigate", pages)

def show_error(fn):
    try:
        return fn()
    except Exception as exc:
        st.error(str(exc))
        return None

def load_categories():
    return request("GET", "/categories") or []

def load_products():
    return request("GET", "/products") or []

def load_customers():
    return request("GET", "/customers") or []

def load_orders():
    return request("GET", "/orders") or []

if page == "Dashboard":
    st.subheader("Business Overview")
    data = show_error(lambda : request("GET", "/dashboard/summary"))
    if data:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Products", data["total_products"])
        c2.metric("Customers", data["total_customers"])
        c3.metric("Orders", data["total_orders"])
        c4.metric("Revenue", f"₹{data["revenue"]:,.2f}")

        st.subheader("Low stock product (5 or Fewer)")
        low = data["low_stock_product"]
        st.dataframe(pd.DataFrame(low), use_container_width=True, hide_index=True)

    sales = show_error(lambda : request("GET", "/dashboard/monthly-sales"))
    if sales:
        st.subheader("Monthly Sales")
        df = pd.DataFrame(sales)
        if not df.empty:
            fig = px.bar(df, x="month", y="revenue", title="Revenue by Month")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No sales data yet. Create an order to populate this chart")

elif page == "Categories":
    st.subheader("Category Management")
    with st.form("add_category"):
        name = st.text_input("Category name")
        submitted = st.form_submit_button("Add Category")
        if submitted:
            if name.strip():
                result = show_error(lambda : request("POST", "/categories", json={"name": name.strip()}))
                if result:
                    st.success("Category Added")
                    st.rerun()
                else:
                    st.warning("Enter a category")

    categories = show_error(load_categories)
    if categories:
        st.dataframe(pd.DataFrame(categories), use_container_width=True, hide_index=True)
        category_map = {f"{c["id"]} - {c["name"]}": c["id"] for c in categories}
        selected = st.selectbox("Delete Category", list(category_map))
        if st.button("Delete Selected Category"):
            result = show_error(lambda : request("DELETE", f"/categories/{category_map[selected]}"))
            if result:
                st.success(result["message"])
                st.rerun()

elif page == "Products":
    st.subheader("Product Management")
    categories = show_error(load_categories) or []
    if not categories:
        st.info("Create a category first")
    else:
        cat_map = {f"{c["id"]} - {c["name"]}": c["id"] for c in categories}
        with st.expander("Add Product", expanded=True):
            with st.form("add_product"):
                name = st.text_input("Product Name")
                description = st.text_area("Description")
                price = st.number_input("Price", min_value=0.0)
                stock = st.number_input("Initial Stock", min_value=0, step=1)
                category = st.selectbox("Category", list(cat_map))
                submitted = st.form_submit_button("Save Product")
            if submitted:
                payload = {"name" : name, "description": description, "price": price,
                           "stock": int(stock), "category_id": cat_map[category]}
                result = show_error(lambda : request("POST", "/products", json=payload))
                if result:
                    st.success("Product Created")
                    st.rerun()

        st.subheader("Products")
        search = st.text_input("Search Product")
        low_only = st.checkbox("Show low-stock products only")
        params = {"search": search, "low_stock": low_only}
        products = show_error(lambda : request("GET", "/products", params=params))
        if products:
            df = pd.DataFrame([{
                "ID": p["id"], "Name":p["name"], "Category":p["category"]["name"], 
                "price":p["price"], "Stock":p["stock"]
            } for p in products])
            st.dataframe(df, use_container_width=True, hide_index=True)
            product_ids = {f"{p["id"]} - {p["name"]}": p for p in products}
            choice = st.selectbox("Choose Product to edit/delete", list(product_ids))
            selected = product_ids[choice]
            with st.expander("Edit Selected Product"):
                with st.form("edit_product"):
                    new_name = st.text_input("Name", selected["name"])
                    new_desc = st.text_area("Description", selected["description"])
                    new_price = st.number_input("Price", min_value = 0.0, value=float(selected["price"]))
                    new_stock = st.number_input("Stock", min_value=0, value = int(selected["stock"]))
                    current_cat = next((k for k, v in cat_map.items() if v == selected["category_id"]), list(cat_map)[0])
                    new_cat = st.selectbox("Category", list(cat_map), index=list(cat_map).index(current_cat))
                    save = st.form_submit_button("Update Product")
                    if save:
                        payload = {"name": new_name, "description": new_desc or None,
                                "price": new_price, "stock": int(new_stock),
                                "category_id": cat_map[new_cat]}
                        result = show_error(lambda : request("PUT", f"/products/{selected["id"]}", json=payload))
                        if result:
                            st.success("Product Updated")
                            st.rerun()
            if st.button("Delete Product"):
                result = show_error(lambda : request("DELETE", f"/products/{selected["id"]}"))
                if result:
                    st.success(result["message"])
                    st.rerun()
        else:
            st.info("No Products found")

elif page == "Customers":
    st.subheader("Customer Management")
    with st.form("add_customer"):
        name = st.text_input("Customer Name")
        email = st.text_input("Email")
        phone = st.text_input("Phone (Optional)")
        submitted = st.form_submit_button("Add customer")
    if submitted:
        result = show_error(lambda : request("POST", "/customers", json = {"name":name, "email":email, "phone":phone or None}))
        if result:
            st.success("Customer Added")
            st.rerun()
    customers = show_error(load_customers) or []
    if customers:
        st.dataframe(pd.DataFrame(customers), use_container_width=True, hide_index=True)
    else:
        st.info("No customers found.")

            
elif page == "Orders":
    st.subheader("Order Management")
    customers = show_error(load_customers) or []
    products = show_error(load_products) or []
    if customers and products:
        customer_map = {f"{c['id']} - {c['name']} ({c['email']})": c["id"] for c in customers}
        product_map = {f"{p["id"]} - {p["name"]} (stock: {p["stock"]})" : p for p in products}
        with st.expander("Create order", expanded=True):
            with st.form("create_order"):
                customer = st.selectbox("Customer", list(customer_map))
                selected_products = st.multiselect("Products", list(product_map))
                quantities = {}
                for item in selected_products:
                    quantities[item] = st.number_input(
                        f"Quantity for {item}", min_value=1, value=1, step=1, key=f"qty_{item}"
                    )
                submitted = st.form_submit_button("Place Order")
            if submitted:
                if not selected_products:
                    st.warning("Select at least one product.")
                else:
                    payload = {
                        "customer_id":customer_map[customer],
                        "items": [
                            {"product_id":product_map[item]["id"], "quantity": int(quantities[item])}
                            for item in selected_products
                        ]
                    }
                    result = show_error(lambda : request("POST", "/orders", json=payload))
                    if result:
                        st.success(f"Order #{result["id"]} placed. Total ₹{result['total_amount']:,.2f}")
                        st.rerun()
    else:
        st.info("Add at least one customer and one product before creating an order.")    

    orders = show_error(load_orders) or []
    if orders:
        st.subheader("Existing Orders")
        order_rows = [{
            "Order ID": o["id"], "Customer ID": o["customer_id"], 
            "Date": o["order_date"], "Status": o["status"],
            "Total": o["total_amount"], "Items": len(o["items"])
        } for o in orders]
        st.dataframe(pd.DataFrame(order_rows), use_container_width=True, hide_index=True)
        order_map = {f"Order #{o["id"]} - {o["status"]} - ₹{o['total_amount']:.2f}": o for o in orders}
        selected_order = st.selectbox("Select Order", list(order_map))
        order = order_map[selected_order]
        st.write("Order Items")
        st.dataframe(pd.DataFrame(order["items"]), use_container_width=True, hide_index=True)
        if order["status"] != "Cancelled":
            statuses = ["Processing", "Shipped", "Delivered", "Cancelled"]
            new_status = st.selectbox("Update Status", statuses)
            if st.button("Update Order Status"):
                result = show_error(lambda: request(
                    "PUT", f"/orders/{order['id']}/status", json={"status": new_status}
                ))
                if result:
                    st.success("Order status updated")
                    st.rerun()
    else:
        st.info("No orders yet.")

