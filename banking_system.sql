CREATE DATABASE banking_system;
USE banking_system;
SELECT * FROM accounts;
SELECT * FROM transactions;
CREATE TABLE accounts(
    account_id INT PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(100),
    username VARCHAR(50) UNIQUE,
    password VARCHAR(50),
    balance DECIMAL(10,2) DEFAULT 0
);

CREATE TABLE transactions(
    id INT AUTO_INCREMENT PRIMARY KEY,
    account_id INT,
    type VARCHAR(20),
    amount DECIMAL(10,2),
    date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (account_id) REFERENCES accounts(account_id)
);
INSERT INTO accounts (name, username, password, balance) VALUES
('Vijay', 'vijay', '1234', 10000),
('Rahul', 'rahul', '1234', 5000);

DELIMITER $$

CREATE PROCEDURE deposit_money(IN acc_id INT, IN amt DECIMAL(10,2))
BEGIN
    UPDATE accounts SET balance = balance + amt WHERE account_id = acc_id;

    INSERT INTO transactions(account_id, type, amount)
    VALUES (acc_id, 'deposit', amt);
END $$

DELIMITER ;

DELIMITER $$

CREATE PROCEDURE withdraw_money(IN acc_id INT, IN amt DECIMAL(10,2))
BEGIN
    DECLARE bal DECIMAL(10,2);

    SELECT balance INTO bal FROM accounts WHERE account_id = acc_id;

    IF bal >= amt THEN
        UPDATE accounts SET balance = balance - amt WHERE account_id = acc_id;

        INSERT INTO transactions(account_id, type, amount)
        VALUES (acc_id, 'withdraw', amt);
    ELSE
        SELECT 'Insufficient Balance';
    END IF;
END $$

DELIMITER ;

DROP PROCEDURE IF EXISTS transfer_money;

DELIMITER $$

CREATE PROCEDURE transfer_money(
    IN from_acc INT,
    IN to_acc INT,
    IN amt DECIMAL(10,2)
)
BEGIN
    DECLARE bal DECIMAL(10,2);
    DECLARE receiver_exists INT;

    START TRANSACTION;

    -- check sender balance
    SELECT balance INTO bal FROM accounts WHERE account_id = from_acc;

    -- check receiver exists
    SELECT COUNT(*) INTO receiver_exists FROM accounts WHERE account_id = to_acc;

    IF receiver_exists = 0 THEN
        ROLLBACK;
        SELECT 'Receiver account does not exist' AS message;

    ELSEIF bal < amt THEN
        ROLLBACK;
        SELECT 'Insufficient balance' AS message;

    ELSE
        -- deduct from sender
        UPDATE accounts SET balance = balance - amt WHERE account_id = from_acc;

        -- add to receiver
        UPDATE accounts SET balance = balance + amt WHERE account_id = to_acc;

        -- insert transactions
        INSERT INTO transactions(account_id, type, amount)
        VALUES (from_acc, 'transfer_out', amt);

        INSERT INTO transactions(account_id, type, amount)
        VALUES (to_acc, 'transfer_in', amt);

        COMMIT;

        SELECT 'Transfer successful' AS message;
    END IF;

END $$

DELIMITER ;