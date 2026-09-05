from multiprocessing import freeze_support


def main():
    import uvicorn

    from mt3d_backend.desktop import create_desktop_app

    uvicorn.run(
        create_desktop_app(),
        host="127.0.0.1",
        port=18765,
        loop="asyncio",
        http="h11",
        ws="none",
        reload=False,
    )


if __name__ == "__main__":
    freeze_support()
    main()