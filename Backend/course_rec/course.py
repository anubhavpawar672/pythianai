import instructor
import pandas as pd
import numpy as np
import os
from openai import OpenAI
from typing import List, Dict,Optional, Union
from pydantic import BaseModel, Field

class courseRec():
    
    def __init__(self):
        self.df1=pd.read_csv('employee.csv')
        self.df2=pd.read_csv('learning.csv') 
        

    def course_history(self,employee_id,columns=['course_status', 'course_name','course_id'])->list[str]:
        '''returns all completed courses by a specific user'''
        #get the course history of the employee
        course_history=self.df2[self.df2['employee_id']==employee_id]
        course_history=course_history[columns].values
        #update the course history to contain oly those where course_status = completed
        course_history=[i for i in course_history if i[0]=='Course  Completed']
        
        #return df 
        course_history=pd.DataFrame(course_history,columns=columns)
        course_history.drop('course_status',axis=1,inplace=True)
        #change to list conytaining the values in the column and return
        course_history=course_history['course_name'].values
        #create a list of dictionaries with the course name and the course id
        
        
        return course_history
    
    def l1_employees(self,employee_id):
        '''get all the employees with l1_manager code same from df1 specifically'''
        #from df1 get all the employees with l1_manager code same as the l1_manager code of the employee_id
        l1_manager_code=self.df1[self.df1['employee_id']==int(employee_id)]['l1_manager_code'].values[0]
        #get all the employees with the same l1_manager code
        employees=self.df1[self.df1['l1_manager_code']==l1_manager_code]
        #get the employee codes
        employee_nums=employees['employee_id'].values

        return employee_nums
    
    def l2_employees(self,employee_id):

        '''get all the employees with l2_manager code same from df1 specifically'''
        #from df1 get all the employees with l2_manager code same as the l2_manager code of the employee_id
        l2_manager_code=self.df1[self.df1['employee_id']==employee_id]['l2_manager_code'].values[0]
        #get all the employees with the same l2_manager code
        employees=self.df1[self.df1['l2_manager_code']==l2_manager_code]
        #get the employee codes
        employee_nums=employees['employee_id'].values
        

        return employee_nums

    def get_employee_details(self,employee_id,required_columns,as_dict=False):
        '''get the details of the employee with the employee_id'''
        #get the employee details
        employee_details=self.df1[self.df1['employee_id']==employee_id]
        #get the required columns
        employee_details=employee_details[required_columns].values
        #return as a ldictionary if as_dict is True . The key is the column name and the value is the value in the column
        if as_dict:
            employee_details=dict(zip(required_columns,employee_details[0]))
        else:
            #convert numpy array to list
            employee_details=employee_details[0].tolist()
        return employee_details
    
    def get_course_recommendations(self,employee_id,as_dict=False):
        '''get the course recommendations for the employee'''
        #get the course history of the employee
        l1_employees=self.l1_employees(employee_id)
        # l2_employees=self.l2_employees(employee_id)

        useful_features = ['gender','employment_status', 'employment_type',
                    'grade', 'designation',
                    'department', 'worksite', 'job_role',
                    'leadership_level', 'confirmation_status'] #features for extracting the employee details
        
        #make a dictionary of all the employees their details and their course history
        employee_details={}
        for employee in l1_employees:
            employee_details[employee]=self.get_employee_details(employee,useful_features,as_dict)
            if as_dict:
                employee_details[employee]['course_history']=self.course_history(employee)
            else:
                employee_details[employee].append(self.course_history(employee))

        user_details={}
        user_details[employee_id]=self.get_employee_details(employee_id,useful_features,as_dict)
        if as_dict:
            user_details[employee_id]['course_history']=self.course_history(employee_id)
        else:
            user_details[employee_id].append(self.course_history(employee_id))

        # for employee in l2_employees:
           
        #     employee_details[employee]=get_employee_details(employee,useful_features)
        #     if as_dict:
        #         employee_details[employee]['course_history']=self.course_history(employee)
        #     else:
        #         employee_details[employee].append(self.course_history(employee))
        return employee_details,user_details
    
class QueryPlan(BaseModel):
    # root_question: str = Field(..., description="The root question that the user asked")
    # final_answer: str = Field(..., description="An response to the root question that the user asked")
    # plan: List[Endpoints] = Field(
    #     ..., description="""The plan to answer the root question by querying different endpoints available in the graphql api
    #     Make sure every information is present and to answer the question and decompose the question properly into each of it's respective endpoints"""
    # )
    courses: List[str] = Field(..., description="The course names of the courses related to leadership the user can enroll in. The names should match exactly as those in the course history of the employees")


class getRecommendations():

    def __init__(self):
        openai_key = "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"
        self.client = instructor.patch(OpenAI(api_key=openai_key))
    
    def get_recommendations(self, employee_id: str) -> QueryPlan:
        course=courseRec()
        employee_details,employee_history=course.get_course_recommendations(employee_id,as_dict=False)
        # print(employee_details)
        retrival = self.client.chat.completions.create(
            model="gpt-4o",
            response_model=QueryPlan,
            temperature=0,
            messages= [
                {
                    "role": "system",
                    "content": '''You are a query understanding system capable of analyzing and recommending courses suitable for a user to do using the user's course history and the courses done by the employees.
                    ----------------
                    The details provided for each employee are as follows
                    'gender','employment_status', 'employment_type',
                    'grade', 'designation',
                    'department', 'worksite', 'job_role',
                    'leadership_level', 'confirmation_status',courses done by the employee
                    --------

                    Below are the details of the employees and the courses they have done
                    {employee_details}
                    ----------------
                    Below are the details of the user and the courses they have done
                    {employee_history}

                    Make sure the course names are exactly as those in the course history of the employees
                    ''',

                },
                {
                    "role": "user",
                    "content": "Now give me course recommendations based on the details provided above",
                },
            ],
        )

        return(retrival)
    
if __name__ == '__main__':
    course=courseRec()
    # employee_details,employee_history=course.get_course_recommendations(1523937,as_dict=False)
    # print(employee_details)
    # print(employee_history)
    recommendations=getRecommendations()
    print(recommendations.get_recommendations(1523937))
    