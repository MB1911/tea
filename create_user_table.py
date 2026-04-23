from db_config import get_db_connection

def create_user_table():
    connection = get_db_connection()
    if connection is None:
        print("Failed to connect to database")
        return
    
    try:
        cursor = connection.cursor()
        
        # Create user table
        create_table_query = """
        CREATE TABLE IF NOT EXISTS user (
            id INT PRIMARY KEY AUTO_INCREMENT,
            username VARCHAR(50) NOT NULL,
            password VARCHAR(100) NOT NULL
        )
        """
        cursor.execute(create_table_query)
        print("User table created successfully")
        
        # Insert one record
        insert_query = """
        INSERT INTO user (id, username, password) VALUES (%s, %s, %s)
        """
        cursor.execute(insert_query, (1, 'vedu', 'vedu'))
        connection.commit()
        print("Record inserted successfully")
        print(f"Inserted user: id=1, username=vedu, password=vedu")
        
    except Exception as e:
        print(f"Error: {e}")
        connection.rollback()
    finally:
        cursor.close()
        connection.close()

if __name__ == "__main__":
    create_user_table()
