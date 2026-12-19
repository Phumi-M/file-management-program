from ui.main_window import FileManagerWindow


def run_tests():
    active = FileManagerWindow._gold_button_image()
    hover = FileManagerWindow._gold_button_image(hover=True)

    assert active.size == (214, 40)
    assert active.getpixel((0, 0))[3] == 0
    assert active.getpixel((107, 20))[3] == 255
    assert active.getpixel((107, 3))[:3] > active.getpixel((107, 36))[:3]
    assert active.getpixel((107, 20)) != hover.getpixel((107, 20))
    print("PASS: Active and hover navigation surfaces use rounded gold gradients")


if __name__ == "__main__":
    run_tests()
