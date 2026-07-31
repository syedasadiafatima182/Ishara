import flet as ft

def main(page: ft.Page):
    page.title = "Ishara Test"
    page.bgcolor = "#FFF8F0"
    page.add(ft.Text("Ishara is working!", size=30, color="#E85D75"))

ft.app(target=main)
