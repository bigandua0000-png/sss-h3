#include <vector>
#include <filesystem>
#include <fstream>
#include <string>
#include <iostream>

#include "cgi.h"

int main() {
    std::filesystem::create_directory("/var/www/data");
    CGI cgi;

    const std::string& user = auth(cgi);
    const std::string& fname = cgi.query["name"];

    if (fname.empty() || fname.find("/") != std::string::npos || fname.find("..") != std::string::npos) {
        cgi.text_response("Invalid filename '" + fname + "'", 400);
        return 0;
    }

    std::fstream fuser("/opt/user/" + user, std::ios::out | std::ios::app | std::ios::in);
    if (!fuser.is_open()) {
        cgi.text_response("User not found", 400);
        return 0;
    }

    std::ios::openmode mode = std::ios::out | std::ios::noreplace;
    std::string full_path = "/var/www/data/" + fname;

    std::ofstream out(full_path, mode);
    if (!out.is_open()) {
        cgi.text_response("Id already taken", 400);
        fuser.close();
        return 0;
    }

    const size_t MAX_SIZE = 8192;
    std::vector<char> data(MAX_SIZE);
    std::cin.read(data.data(), MAX_SIZE);
    auto size = std::cin.gcount();
    if (size < 0 || size > MAX_SIZE || !std::cin.eof()) {
        cgi.text_response("Input too big", 400);
        out.close();
        std::filesystem::remove(full_path);
        fuser.close();
        return 0;
    }
    
    out.write(data.data(), size);
    out.close();

    if (fuser.fail()) {
        cgi.text_response("File operation failed", 500);
        std::filesystem::remove(full_path);
        fuser.close();
        return 0;
    }

    fuser.clear();
    fuser << fname << std::endl;
    fuser.close();

    std::cout << "\r\nSuccess";
    return 0;
}
