import os
from register import register_face
from recognize import recognize_face
from save_model import save_model

def main():
    while True:
        print("\n--- Face Recognition Attendance System ---")
        print("1. Register a new face")
        print("2. Take attendance")
        print("3. Save model")
        print("4. Exit")

        choice = input("Enter your choice: ")

        if choice == '1':
            register_face()
        elif choice == '2':
            print("\n--- Select Platform ---")
            print("1. Ascend Platform")
            print("2. General Platform (CPU)")
            platform_choice = input("Enter your choice: ")
            if platform_choice == '1':
                recognize_face(use_ascend=True)
            elif platform_choice == '2':
                recognize_face(use_ascend=False)
            else:
                print("Invalid platform choice. Returning to main menu.")
        elif choice == '3':
            save_model()
        elif choice == '4':
            break
        else:
            print("Invalid choice. Please try again.")

if __name__ == '__main__':
    main()